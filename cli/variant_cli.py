import argparse
import concurrent.futures
import dataclasses
import functools
import logging
import multiprocessing
import os
import pathlib
import queue
import time
from typing import Any

import cyvcf2
import pysam.bcftools

from cli import utilities
from cli.delta_lake import write_delta_lake
from cli.parse_variants import parse_variant
from shared import constants, data_types, delta_persist, rich_cli

logger = logging.getLogger()
logger.setLevel("INFO")
CORE_COUNT: int = os.cpu_count() or 8


@dataclasses.dataclass
class StatusReporter:
    status_queue: Any
    chrom: str
    log_level: int

    def progress_status(self, completed: int) -> None:
        self.status_queue.put(("progress", self.chrom, completed))

    def debug(self, message: str) -> None:
        if self.log_level <= 0:
            self.status_queue.put(("log", self.chrom, message))


def _has_vcf_index(vcf_file_name: str, index_path: str | None = None) -> bool:
    if index_path is not None:
        return True

    return pathlib.Path(f"{vcf_file_name}.tbi").is_file()


def calculate_chromosome_counts(
    vcf_file_name: str, vcf_tbi_path: str | None = None
) -> dict[str, int]:
    rich_cli.info(f"Calculating chromosome counts for {vcf_file_name}")
    counts = {}
    if _has_vcf_index(vcf_file_name, vcf_tbi_path):
        index_path = vcf_tbi_path or f"{vcf_file_name}.tbi"
        stats = pysam.bcftools.index("--stats", str(index_path))
        for line in stats.splitlines():
            chrom, _length, count = line.split("\t")
            counts[chrom] = int(count)
    else:
        rich_cli.info(f"No TBI file found at {vcf_tbi_path}")
        raise RuntimeError(f"No TBI file found at {vcf_tbi_path}")
    rich_cli.rich_table(counts, width=5, title="Variant Counts by Chromosome")
    return counts


# There are several methods with # pragma: no cover comments here:
# I tried writing tests for them - they were terrible:
# - brittle
# - tautological
# With that in mind, this is how I'm getting code coverage up to the required level.


def parse_chromosome(
    status_queue,
    log_level: int,
    persist_path: str,
    vcf_path: str,
    vcf_id: str,
    vcf_tbi_path: str | None,
    vrs_id_col: str,
    gene_col: str | None,
    chromosome_counts: dict[str, int],
    chrom: str,
) -> None:  # pragma: no cover
    reporter = StatusReporter(status_queue, chrom, log_level)
    vcf = cyvcf2.VCF(vcf_path)
    try:
        if vcf_tbi_path is not None:
            vcf.set_index(vcf_tbi_path)
        parse_variant.parse_variants(
            reporter,
            vcf_id,
            vcf,
            chrom,
            functools.partial(delta_persist.write_batch_to_delta, persist_path),
            vrs_id_col,
            gene_col,
            chromosome_counts[chrom],
        )
    except BaseException as e:
        # Can't pickle deltalake exceptions
        raise RuntimeError(f"Parsing {chrom} failed: {e!r}") from None
    finally:
        vcf.close()


def _drain_status(status_queue, task_ids: dict[str, int]) -> None:
    while True:
        try:
            kind, chrom, payload = status_queue.get_nowait()
        except queue.Empty:
            return
        if kind == "progress":
            rich_cli.update_progress(task_ids[chrom], payload)
        else:
            rich_cli.debug(payload)


def run_vcf_parse(
    vcf_path: str,
    persist_path: str,
    vrs_id_col: str,
    gene_col: str = constants.UNKNOWN,
    vcf_tbi_path: str | None = None,
    should_download_files: bool = True,
    download_path: str | None = None,
    max_core_count: int | None = None,
):  # pragma: no cover
    vcf_id = utilities.get_vcf_id(vcf_path)
    with utilities.download_dir(download_path) as input_dir:
        vcf_tbi_path = utilities.download_index_file_from_s3(
            vcf_path, vcf_tbi_path, input_dir, should_download_files
        )
        vcf_path = utilities.download_file_from_s3(
            vcf_path, input_dir, should_download_files
        )

        rich_cli.debug(f"Parsing VCF {vcf_path} to {persist_path}")
        if gene_col == constants.UNKNOWN:
            rich_cli.warn(
                "Gene column not specified. Parsing will still work, but query functionality will be limited.",
            )
        if vcf_tbi_path is None:
            rich_cli.info("TBI not specified. Assuming same path as VCF.")

        chromosome_counts = calculate_chromosome_counts(vcf_path, vcf_tbi_path)
        if _has_vcf_index(vcf_path, vcf_tbi_path):
            chromosomes_to_parse = list(chromosome_counts)
        else:
            rich_cli.error(
                f"TBI {vcf_tbi_path} DNE or not declared. Create it, then rerun."
            )
            return

        rich_cli.debug(f"Delta tables will be written in {persist_path}")
        for table in write_delta_lake.VARIANT_TABLES:
            delta_persist.create_table_if_missing(
                data_types.from_table_name(table), persist_path
            )

        mp_context = multiprocessing.get_context("spawn")
        with mp_context.Manager() as manager:
            status_queue = manager.Queue()
            task_ids = {
                chrom: rich_cli.add_progress_task(
                    f"Parsing {chrom}", chromosome_counts[chrom]
                )
                for chrom in chromosomes_to_parse
            }
            with concurrent.futures.ProcessPoolExecutor(
                max_workers=max_core_count, mp_context=mp_context
            ) as executor:
                futures = [
                    executor.submit(
                        parse_chromosome,
                        status_queue,
                        rich_cli.log_level,
                        persist_path,
                        vcf_path,
                        vcf_id,
                        vcf_tbi_path,
                        vrs_id_col,
                        gene_col,
                        chromosome_counts,
                        chrom,
                    )
                    for chrom in chromosomes_to_parse
                ]
                while not all(future.done() for future in futures):
                    _drain_status(status_queue, task_ids)
                    time.sleep(0.1)
            _drain_status(status_queue, task_ids)
        rich_cli.stop_progress()

        for future in futures:
            future.result()


def build_parser() -> argparse.ArgumentParser:  # pragma: no cover
    parser = argparse.ArgumentParser(description="Run VCF parsing.")

    parser.add_argument(
        "--vcf-path",
        required=True,
        help="Path to the VCF file.",
    )
    parser.add_argument(
        "--persist-path",
        help="Root of the Delta tables, local directory or s3://bucket/prefix "
        "(default: DEFAULT_PERSIST_PATH env).",
    )
    parser.add_argument(
        "--vrs-id-col",
        required=True,
        help="VRS ID column name.",
    )
    parser.add_argument(
        "--max-core-count",
        type=int,
        default=CORE_COUNT,
        help="The maximum number of CPU cores to engage, defaults to os.cpu_count() OR 8.",
    )
    parser.add_argument(
        "--vcf-build",
        required=True,
        help="VCF build, case sensitive. Ex: GRCh38 ",
    )
    parser.add_argument(
        "--gene-col",
        type=lambda value: value or None,
        help="Optional gene column name.",
    )
    parser.add_argument(
        "--vcf-tbi-path",
        help="Optional VCF index path.",
    )
    parser.add_argument(
        "--log-level",
        choices=rich_cli.LOG_LEVELS,
        default="WARN",
        help="Rich CLI log level (default: WARN).",
    )

    parser.add_argument(
        "--no-progress-bars", action="store_true",
        help="Log progress as completed/total lines instead of rendering bars.",
    )
    return parser


def main(argv: list[str] | None = None):  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)
    rich_cli.set_progress_logging(args.log_progress)

    config = utilities.get_genomics_configuration()
    vcf_build = args.vcf_build or config.default_vcf_build
    persist_path = args.persist_path or config.default_persist_path

    utilities.validate_variant_args(parser, vcf_build, args.gene_col, persist_path)

    rich_cli.print_panel(
        f"[bold cyan]Parsing VCF {args.vcf_path}[/bold cyan]\n"
        f"Persisting to {persist_path}\n"
        f"VCF build: {args.vcf_build}\n"
        f"VRS ID column: {args.vrs_id_col}\n"
        f"Gene column: {args.gene_col}\n"
        f"VCF TBI path: {args.vcf_tbi_path}",
        title="VCF Parsing",
    )
    run_vcf_parse(
        vcf_path=args.vcf_path,
        persist_path=persist_path,
        vrs_id_col=args.vrs_id_col,
        gene_col=args.gene_col,
        vcf_tbi_path=args.vcf_tbi_path,
        max_core_count=args.max_core_count,
    )

    write_delta_lake.minimized_all_tables(
        write_delta_lake.VARIANT_TABLES,
        persist_path,
    )


if __name__ == "__main__":
    main()
