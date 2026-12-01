import argparse
import logging

import cumulus_fhir_support as cfs

from cli import header_cli, utilities, variant_cli
from cli.iceberg_processor import local_s3_convert
from shared import rich_cli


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
    if args.load_to_iceberg:
        config.validate_required_iceberg_settings()

    vcf_build = args.vcf_build or config.default_vcf_build

    is_s3_persist_path = not cfs.FsPath(args.persist_path).is_local
    base_persist_path = (
        args.persist_path
        if args.persist_path and not is_s3_persist_path
        else config.default_persist_path
    )

    utilities.validate_header_args(
        parser,
        vcf_build,
        args.mrn_mapping_path,
        args.athena_mapping_path,
        base_persist_path,
    )
    utilities.validate_variant_args(parser, vcf_build, args.gene_col, base_persist_path)
    persist_path = utilities.get_persist_path(
        base_persist_path,
        args.vcf_path,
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
            persist_path=base_persist_path,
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
            persist_path=persist_path,
            vrs_id_col=args.vrs_id_col,
            gene_col=args.gene_col,
            vcf_tbi_path=vcf_tbi_path,
            should_download_files=False,
            download_path=download_path,
        )

        if args.load_to_iceberg:
            local_s3_convert.convert_all_tables_to_iceberg(
                local_s3_convert.HEADER_TABLES + local_s3_convert.VARIANT_TABLES,
                persist_path,
                config.warehouse,
                config.namespace,
                config.output_bucket,
            )


if __name__ == "__main__":
    main()
