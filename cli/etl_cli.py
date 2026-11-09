import argparse
import logging
import pathlib

from rich.default_styles import args


from cli import header_cli, variant_cli
from shared import rich_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run header parsing and sample hydration."
    )

    parser.add_argument("--vcf-path", required=True, help="Path to the VCF file.")
    parser.add_argument(
        "--persist-path",
        required=True,
        help="Directory where parquet files will be written.",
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
MRN mapping path: {args.mrn_mapping_path}
        f"[bold cyan]Parsing VCF {args.vcf_path}[/bold cyan]\n"
        f"VCF build: {args.vcf_build}\n"
        f"VRS ID column: {args.vrs_id_col}\n"
        f"Gene column: {args.gene_col}\n"
        f"VCF TBI path: {args.vcf_tbi_path}",""",
        title="Header and Variant Parsing",
    )

    header_parse_result = header_cli.main(argv)

    variant_parse_result = variant_cli.main(argv)


if __name__ == "__main__":
    main()
