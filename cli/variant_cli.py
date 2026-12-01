import argparse
import concurrent.futures
import logging
import os
import pathlib
import warnings

import cumulus_fhir_support as cfs
import cyvcf2

from cli import utilities
from cli.iceberg_processor import local_s3_convert
from cli.parse_variants import parse_variant
from shared import constants, data_types, pq_persist, rich_cli

logger = logging.getLogger()
logger.setLevel("INFO")
CORE_COUNT: int = os.cpu_count() or 8


def _has_vcf_index(vcf_file_name: str, index_path: str | None = None) -> bool:
    if index_path is not None:
        return True

    return pathlib.Path(f"{vcf_file_name}.tbi").is_file()


def calculate_chromosome_counts(
    vcf_file_name: str, vcf_tbi_path: str | None = None
) -> dict[str, int]:
    rich_cli.info(f"Calculating chromosome counts for {vcf_file_name}")
    rich_cli.info("This could take a few minutes...")
    vcf = cyvcf2.VCF(vcf_file_name, lazy=True)
    try:
        if vcf_tbi_path is not None:
            vcf.set_index(vcf_tbi_path)
        if _has_vcf_index(vcf_file_name, vcf_tbi_path):
            with warnings.catch_warnings():
                # These warning messages are useless and spammy. Silencing
                warnings.filterwarnings(
                    "ignore",
                    message=r"^no intervals found for .* at .*",
                    category=UserWarning,
                )
                counts = {
                    chrom: count
                    for chrom in vcf.seqnames
                    if (count := sum(1 for _ in vcf(chrom))) > 0
                }
        else:
            counts = {}
            for variant in vcf:
                counts[variant.CHROM] = counts.get(variant.CHROM, 0) + 1
    finally:
        vcf.close()
    rich_cli.rich_table(counts, width=5, title="Chromosome Counts")
    return counts


def run_vcf_parse(
    vcf_path: str,
    persist_path: str,
    vrs_id_col: str,
    gene_col: str = constants.UNKNOWN,
    vcf_tbi_path: str | None = None,
    should_download_files: bool = True,
    download_path: str | None = None,
):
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
        rich_cli.debug(f"Parquets will be persisted to {persist_path}")
        pq_persist.root = persist_path
        rich_cli.info("Initializing database...")
        for rows in [
            data_types.ParsedVariantList(),
            data_types.AnnotationList(),
            data_types.SampleVariantList(),
        ]:
            rich_cli.debug(f"Initializing table {rows.table_name()}")
            pq_persist.schema_from_local_iceberg(rows).as_arrow()

        chromosome_counts = calculate_chromosome_counts(vcf_path, vcf_tbi_path)
        if _has_vcf_index(vcf_path, vcf_tbi_path):
            chromosomes_to_parse = list(chromosome_counts)
        else:
            rich_cli.error(
                f"TBI {vcf_tbi_path} DNE or not declared. Create it, then rerun."
            )
            return

        def parse_chromosome(chrom: str) -> None:
            vcf = cyvcf2.VCF(vcf_path)
            try:
                if vcf_tbi_path is not None:
                    vcf.set_index(vcf_tbi_path)
                parse_variant.parse_variants(
                    vcf_id,
                    vcf,
                    chrom,
                    pq_persist.write_to_local_pq,
                    vrs_id_col,
                    gene_col,
                    chromosome_counts[chrom],
                )
            finally:
                vcf.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=CORE_COUNT) as executor:
            list(executor.map(parse_chromosome, chromosomes_to_parse))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run VCF parsing.")

    parser.add_argument(
        "--vcf-path",
        required=True,
        help="Path to the VCF file.",
    )
    parser.add_argument(
        "--persist-path",
        required=True,
        help="Persist destination path.",
    )
    parser.add_argument(
        "--vrs-id-col",
        required=True,
        help="VRS ID column name.",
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
        "--load-to-iceberg",
        action="store_true",
        help="Include to load parsed results to Iceberg tables",
    )

    return parser


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)

    config = utilities.get_genomics_configuration()
    if args.load_to_iceberg:
        config.validate_required_iceberg_settings()

    vcf_build = args.vcf_build or config.default_vcf_build

    is_s3_persist_path = not cfs.FsPath(args.persist_path).is_local
    base_persist_path = (
        args.persist_path if not is_s3_persist_path else config.default_persist_path
    )

    utilities.validate_variant_args(parser, vcf_build, args.gene_col, base_persist_path)
    persist_path = utilities.get_persist_path(base_persist_path, args.vcf_path)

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
    )

    if args.load_to_iceberg:
        local_s3_convert.convert_all_tables_to_iceberg(
            local_s3_convert.VARIANT_TABLES,
            persist_path,
            config.warehouse,
            config.namespace,
            config.output_bucket,
        )


if __name__ == "__main__":
    main()
