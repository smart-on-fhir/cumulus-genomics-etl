import argparse
import logging
import os

import boto3
import cyvcf2

from cli import shared
from hydrate_sample import deidentify, sample_query
from iceberg_processor import local_s3_convert
from parse_headers import parse_header
from shared import data_types, pq_persist, rich_cli

s3_client = boto3.client("s3")


def run_parse_headers(
    vcf_path: str,
    persist_path: str,
    vcf_build: str,
    vcf_tbi_path: str | None = None,
    remote_vcf_path: str | None = None,
) -> list[str]:
    vcf = cyvcf2.VCF(vcf_path)
    if vcf_tbi_path is None:
        rich_cli.info("TBI not specified. Assuming same path as VCF.")
    else:
        vcf.set_index(vcf_tbi_path)
    pq_persist.root = persist_path
    samples = parse_header.parse_vcf_headers(
        remote_vcf_path or vcf_path, vcf, pq_persist.write_to_local_pq, vcf_build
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
    should_download_files: bool = True,
    download_path: str | None = None,
):
    persist_path = shared.get_persist_path(persist_path, vcf_path)

    mapping_bucket = os.environ.get("MAPPING_BUCKET")
    with shared.download_dir(download_path) as input_dir:
        (
            local_athena_mapping_path,
            local_mrn_mapping_path,
            local_vcf_path,
            local_vcf_tbi_path,
        ) = shared.download_input_files_from_s3(
            s3_client,
            input_dir,
            athena_mapping_path,
            mrn_mapping_path,
            mapping_bucket,
            vcf_path,
            vcf_tbi_path,
            should_download_files,
        )

        sample_ids = run_parse_headers(
            local_vcf_path, persist_path, vcf_build, local_vcf_tbi_path, vcf_path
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
                vcf_path,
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


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)

    rich_cli.print_panel(
        f"""VCF path: {args.vcf_path}
TBI path: {args.vcf_tbi_path}
Output path: {args.persist_path}
VCF build: {args.vcf_build}
Athena mapping path: {args.athena_mapping_path}
MRN mapping path: {args.mrn_mapping_path}""",
        title="VCF Parsing",
    )

    athena_genomics_warehouse = os.environ.get("ATHENA_GENOMICS_WAREHOUSE")
    athena_genomics_namespace = os.environ.get("ATHENA_GENOMICS_NAMESPACE")
    bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    shared.validate_athena_configuration(
        args.load_to_iceberg,
        athena_genomics_warehouse,
        athena_genomics_namespace,
        bucket,
    )

    run(
        vcf_path=args.vcf_path,
        persist_path=args.persist_path,
        vcf_build=args.vcf_build,
        athena_mapping_path=args.athena_mapping_path,
        mrn_mapping_path=args.mrn_mapping_path,
        vcf_tbi_path=args.vcf_tbi_path,
    )
    
    if args.load_to_iceberg:
        local_s3_convert.convert_all_tables_to_iceberg(
            s3_client,
            local_s3_convert.VARIANT_TABLES,
            args.persist_path,
            athena_genomics_warehouse,
            athena_genomics_namespace,
            bucket,
        )


if __name__ == "__main__":
    main()
