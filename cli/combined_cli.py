import argparse
import logging

from cli import header_cli, utilities, variant_cli
from cli.delta_lake import upload_delta_lake
from shared import constants, rich_cli


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        description="Run header and variant parsing and sample hydration.",
        parents=[
            header_cli.build_parser(),
            variant_cli.build_parser(),
        ],
        conflict_handler="resolve",
    )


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
    utilities.validate_variant_args(parser, vcf_build, args.gene_col, persist_path)
    staging_path = utilities.get_persist_path(
        constants.LOCAL_STAGING_PATH, args.vcf_path
    )

    if not args.vcf_tbi_path:
        vcf_tbi_path = f"{args.vcf_path}.tbi"
    else:
        vcf_tbi_path = args.vcf_tbi_path

    rich_cli.print_panel(
        (
            f"VCF path: {args.vcf_path}\n"
            f"TBI path: {vcf_tbi_path}\n"
            f"Output path: {persist_path}\n"
            f"VCF build: {vcf_build}\n"
            f"Athena mapping path: {args.athena_mapping_path}\n"
            f"MRN mapping path: {args.mrn_mapping_path}\n"
            f"[bold cyan]Parsing VCF headers and variants {args.vcf_path}[/bold cyan]\n"
            f"VRS ID column: {args.vrs_id_col}\n"
            f"Gene column: {args.gene_col}\n"
        ),
        title="Header and Variant Parsing",
    )

    with utilities.download_dir() as download_path:
        utilities.download_input_files_from_s3(
            download_path,
            args.athena_mapping_path,
            args.mrn_mapping_path,
            config.mapping_bucket,
            args.vcf_path,
            vcf_tbi_path,
        )

        header_cli.run(
            vcf_path=args.vcf_path,
            persist_path=constants.LOCAL_STAGING_PATH,
            vcf_build=vcf_build,
            athena_mapping_path=args.athena_mapping_path,
            mrn_mapping_path=args.mrn_mapping_path,
            mapping_bucket=config.mapping_bucket,
            vcf_tbi_path=vcf_tbi_path,
            should_download_files=False,
            download_path=download_path,
        )

        variant_cli.run_vcf_parse(
            vcf_path=args.vcf_path,
            persist_path=staging_path,
            vrs_id_col=args.vrs_id_col,
            gene_col=args.gene_col,
            vcf_tbi_path=vcf_tbi_path,
            should_download_files=False,
            download_path=download_path,
        )

        upload_delta_lake.upload_all_tables(
            upload_delta_lake.HEADER_TABLES + upload_delta_lake.VARIANT_TABLES,
            staging_path,
            persist_path,
            utilities.get_vcf_id(args.vcf_path),
        )


if __name__ == "__main__":
    main()
