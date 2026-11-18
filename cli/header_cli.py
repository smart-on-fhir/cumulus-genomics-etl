import argparse
import logging

import cyvcf2

from cli import shared
from hydrate_sample import deidentify, sample_query
from iceberg_processor import local_s3_convert
from parse_headers import parse_header
from shared import data_types, pq_persist, rich_cli


def run_parse_headers(
    vcf_path: str,
    persist_path: str,
    vcf_build: str,
    vcf_tbi_path: str | None = None,
    vcf_id: str | None = None,
) -> list[str]:
    vcf = cyvcf2.VCF(vcf_path)
    if vcf_tbi_path is None:
        rich_cli.info("TBI not specified. Assuming same path as VCF.")
    else:
        vcf.set_index(vcf_tbi_path)
    pq_persist.root = persist_path
    samples = parse_header.parse_vcf_headers(
        vcf_id or vcf_path, vcf, pq_persist.write_to_local_pq, vcf_build
    )
    return [s.sample_id for s in samples]


def run_sample_hydrate(
    sample_ids: list[data_types.SampleIndexPair],
    athena_mapping_path: str,
    mrn_mapping_path: str,
    persist_path: str,
    build: str,
    vcf: str,
):
    samples = sample_query.pull_sample_data(sample_ids, build, vcf, mrn_mapping_path)
    samples = deidentify.populate_athena_codes(athena_mapping_path, samples)
    samples = sample_query.hydrate_samples(samples, 1)
    pq_persist.root = persist_path
    pq_persist.write_to_local_pq(samples, "sample", build)


def run(
    vcf_path: str,
    persist_path: str,
    vcf_build: str,
    athena_mapping_path: str,
    mrn_mapping_path: str,
    vcf_tbi_path: str | None = None,
    mapping_bucket: str | None = None,
    should_download_files: bool = True,
    download_path: str | None = None,
):
    persist_path = shared.get_persist_path(persist_path, vcf_path)
    vcf_id = shared.get_vcf_id(vcf_path)

    with shared.download_dir(download_path) as input_dir:
        (
            local_athena_mapping_path,
            local_mrn_mapping_path,
            local_vcf_path,
            local_vcf_tbi_path,
        ) = shared.download_input_files_from_s3(
            input_dir,
            athena_mapping_path,
            mrn_mapping_path,
            mapping_bucket,
            vcf_path,
            vcf_tbi_path,
            should_download_files,
        )

        sample_ids = run_parse_headers(
            local_vcf_path, persist_path, vcf_build, local_vcf_tbi_path, vcf_id
        )
        samples_progress = rich_cli.init_progress("Samples", len(sample_ids))
        samples_task_id = next(
            task.id for task in samples_progress.tasks if task.description == "Samples"
        )
        sample_ids = [
            [
                data_types.SampleIndexPair(sample_id=s, sample_index=global_idx)
                for global_idx, s in enumerate(
                    sample_ids[batch_start : batch_start + 50], start=batch_start
                )
            ]
            for batch_start in range(0, len(sample_ids), 50)
        ]

        for samples in sample_ids:
            run_sample_hydrate(
                samples,
                local_athena_mapping_path,
                local_mrn_mapping_path,
                persist_path,
                vcf_build,
                vcf_id,
            )
            samples_progress.advance(samples_task_id, advance=len(samples))
            if samples_progress.finished:
                samples_progress.stop()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run header parsing and sample hydration."
    )

    shared.create_common_parser_args(parser)
    parser.add_argument(
        "--athena-mapping-path",
        required=True,
        help="Path to the Athena mapping CSV/TSV.",
    )
    parser.add_argument(
        "--mrn-mapping-path",
        required=True,
        help="Path to the MRN mapping CSV/TSV.",
    )

    return parser


def validate_input_args(
    parser,
    vcf_build: str | None,
    mrn_mapping_path: str | None,
    athena_mapping_path: str | None,
    persist_path: str | None,
):
    error_msg = ""
    if not athena_mapping_path:
        error_msg += "--athena-mapping-path is required and there was no env (ATHENA_MAPPING_CSV_PATH) set."
    if not mrn_mapping_path:
        error_msg += "--mrn-mapping-path is required and there was no env (MRN_MAPPING_CSV_PATH) set."
    if not vcf_build:
        error_msg += (
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set."
        )
    if not persist_path:
        error_msg += "--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set."

    if error_msg:
        parser.error(error_msg)


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)

    config = shared.get_genomics_configuration()
    if args.load_to_iceberg:
        config.validate_required_iceberg_settings()

    vcf_build = args.vcf_build or config.default_vcf_build
    athena_mapping_path = args.athena_mapping_path or config.athena_mapping_path
    mrn_mapping_path = args.mrn_mapping_path or config.mrn_mapping_path

    is_s3_persist_path = shared.is_file_in_s3(args.persist_path)
    base_persist_path = (
        args.persist_path if not is_s3_persist_path else config.default_persist_path
    )
    vcf_tbi_path = args.vcf_tbi_path or None

    validate_input_args(
        parser, vcf_build, mrn_mapping_path, athena_mapping_path, base_persist_path
    )
    persist_path = shared.get_persist_path(base_persist_path, args.vcf_path)

    rich_cli.print_panel(
        f"""VCF path: {args.vcf_path}
TBI path: {args.vcf_tbi_path}
Output path: {args.persist_path}
VCF build: {args.vcf_build}
Athena mapping path: {args.athena_mapping_path}
MRN mapping path: {args.mrn_mapping_path}""",
        title="VCF Parsing",
    )

    run(
        vcf_path=args.vcf_path,
        persist_path=base_persist_path,
        vcf_build=vcf_build,
        mapping_bucket=config.mapping_bucket,
        athena_mapping_path=athena_mapping_path,
        mrn_mapping_path=mrn_mapping_path,
        vcf_tbi_path=vcf_tbi_path,
    )

    if args.load_to_iceberg:
        local_s3_convert.convert_all_tables_to_iceberg(
            local_s3_convert.HEADER_TABLES,
            persist_path,
            config.warehouse,
            config.namespace,
            config.output_bucket,
        )


if __name__ == "__main__":
    main()
