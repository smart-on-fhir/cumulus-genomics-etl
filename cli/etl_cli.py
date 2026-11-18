import argparse
import logging
import os
import sys

import boto3

from cli import header_cli, shared, variant_cli
from iceberg_processor import local_s3_convert
from shared import rich_cli

s3_client = boto3.client("s3")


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
    parser.add_argument(
        "--vrs-id-col",
        required=True,
        help="VRS ID column name.",
    )
    parser.add_argument(
        "--gene-col",
        help="Optional gene column name.",
    )

    return parser


def validate_input_args(
    parser,
    vcf_build: str | None,
    mrn_mapping_path: str | None,
    athena_mapping_path: str | None,
    gene_col: str | None,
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

    if not gene_col:
        rich_cli.warn("Gene column unspecified. Queries by gene will not be supported.")

    if error_msg:
        parser.error(error_msg)


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    rich_cli.set_log_level(args.log_level)

    is_s3_persist_path = shared.is_file_in_s3(args.persist_path)
    base_persist_path = (
        args.persist_path
        if not is_s3_persist_path
        else os.environ.get("DEFAULT_PERSIST_PATH")
    )
    persist_path = shared.get_persist_path(
        base_persist_path,
        args.vcf_path,
    )

    vcf_build = args.vcf_build or os.environ.get("DEFAULT_VCF_BUILD")
    athena_mapping_path = args.athena_mapping_path or os.environ.get(
        "ATHENA_MAPPING_CSV_PATH"
    )
    mrn_mapping_path = args.mrn_mapping_path or os.environ.get("MRN_MAPPING_CSV_PATH")

    mapping_bucket = os.environ.get("MAPPING_BUCKET")
    gene_col = args.gene_col or None
    vcf_tbi_path = args.vcf_tbi_path or None

    athena_genomics_warehouse = os.environ.get("ATHENA_GENOMICS_WAREHOUSE")
    athena_genomics_namespace = os.environ.get("ATHENA_GENOMICS_NAMESPACE")
    bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    shared.validate_athena_configuration(
        args.load_to_iceberg,
        athena_genomics_warehouse,
        athena_genomics_namespace,
        bucket,
    )

    validate_input_args(
        parser,
        vcf_build,
        mrn_mapping_path,
        athena_mapping_path,
        args.gene_col,
        persist_path,
    )

    rich_cli.print_panel(
        (
            f"VCF path: {args.vcf_path}\n"
            f"TBI path: {args.vcf_tbi_path}\n"
            f"Output path: {args.persist_path}\n"
            f"VCF build: {args.vcf_build}\n"
            f"Athena mapping path: {args.athena_mapping_path}\n"
            f"MRN mapping path: {args.mrn_mapping_path}\n"
            f"[bold cyan]Parsing VCF headers and variants {args.vcf_path}[/bold cyan]\n"
            f"VRS ID column: {args.vrs_id_col}\n"
            f"Gene column: {gene_col}\n"
        ),
        title="Header and Variant Parsing",
    )

    with shared.download_dir() as download_path:
        shared.download_input_files_from_s3(
            s3_client,
            download_path,
            athena_mapping_path,
            mrn_mapping_path,
            mapping_bucket,
            args.vcf_path,
            vcf_tbi_path,
        )

        header_cli.run(
            vcf_path=args.vcf_path,
            persist_path=base_persist_path,
            vcf_build=vcf_build,
            athena_mapping_path=athena_mapping_path,
            mrn_mapping_path=mrn_mapping_path,
            vcf_tbi_path=vcf_tbi_path,
            should_download_files=False,
            download_path=download_path,
        )

        variant_cli.run_vcf_parse(
            vcf_path=args.vcf_path,
            persist_path=persist_path,
            vrs_id_col=args.vrs_id_col,
            gene_col=gene_col,
            vcf_tbi_path=vcf_tbi_path,
            should_download_files=False,
            download_path=download_path,
        )

        if args.load_to_iceberg:
            local_s3_convert.convert_all_tables_to_iceberg(
                s3_client,
                local_s3_convert.HEADER_TABLES + local_s3_convert.VARIANT_TABLES,
                persist_path,
                athena_genomics_warehouse,
                athena_genomics_namespace,
                bucket,
            )


if __name__ == "__main__":
    main()
