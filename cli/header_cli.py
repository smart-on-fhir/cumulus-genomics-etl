import argparse
import logging

import cyvcf2

from cli import utilities
from cli.delta_lake import local_s3_convert
from cli.hydrate_sample import deidentify, sample_query
from cli.parse_headers import parse_header
from shared import data_types, delta_persist, rich_cli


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
    delta_persist.root = persist_path
    delta_persist.clear_local_pq(
        [
            data_types.VCFList([], [], [], []),
            data_types.AnnotationInfoList(),
            data_types.SampleList([]),
        ]
    )
    samples = parse_header.parse_vcf_headers(
        vcf_id or vcf_path, vcf, delta_persist.write_to_local_pq, vcf_build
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
    delta_persist.root = persist_path
    delta_persist.write_to_local_pq(samples, "sample", build)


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
    persist_path = utilities.get_persist_path(persist_path, vcf_path)
    vcf_id = utilities.get_vcf_id(vcf_path)

    with utilities.download_dir(download_path) as input_dir:
        (
            local_athena_mapping_path,
            local_mrn_mapping_path,
            local_vcf_path,
            local_vcf_tbi_path,
        ) = utilities.download_input_files_from_s3(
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

    parser.add_argument("--vcf-path", required=True, help="Path to the VCF file.")
    parser.add_argument(
        "--persist-path",
        help="Root of the Delta tables, local directory or s3://bucket/prefix "
        "(default: DEFAULT_PERSIST_PATH env).",
    )
    parser.add_argument(
        "--vcf-build",
        required=True,
        help="Reference build for the input VCF (for example GRCh38).",
    )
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
    parser.add_argument(
        "--vcf-tbi-path",
        help="Optional path to the VCF index (.tbi). Defaults to matching the VCF path.",
    )
    parser.add_argument(
        "--log-level",
        choices=rich_cli.LOG_LEVELS,
        default="WARN",
        help="Rich CLI log level (default: WARN).",
    )

    return parser


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)

    config = utilities.get_genomics_configuration()
    vcf_build = args.vcf_build or config.default_vcf_build
    persist_path = args.persist_path or config.default_persist_path

    utilities.validate_header_args(
        parser,
        vcf_build,
        args.mrn_mapping_path,
        args.athena_mapping_path,
        persist_path,
    )
    staging_path = utilities.get_persist_path(config.staging_path, args.vcf_path)

    if not args.vcf_tbi_path:
        vcf_tbi_path = f"{args.vcf_path}.tbi"
    else:
        vcf_tbi_path = args.vcf_tbi_path

    rich_cli.print_panel(
        f"""VCF path: {args.vcf_path}
TBI path: {vcf_tbi_path}
Output path: {persist_path}
VCF build: {args.vcf_build}
Athena mapping path: {args.athena_mapping_path}
MRN mapping path: {args.mrn_mapping_path}""",
        title="VCF Parsing",
    )

    run(
        vcf_path=args.vcf_path,
        persist_path=config.staging_path,
        vcf_build=vcf_build,
        mapping_bucket=config.mapping_bucket,
        athena_mapping_path=args.athena_mapping_path,
        mrn_mapping_path=args.mrn_mapping_path,
        vcf_tbi_path=vcf_tbi_path,
    )

    local_s3_convert.upload_all_tables(
        local_s3_convert.HEADER_TABLES,
        staging_path,
        persist_path,
        utilities.get_vcf_id(args.vcf_path),
    )


if __name__ == "__main__":
    main()
