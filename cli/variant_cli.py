import argparse
import logging
import os
import pathlib

import cyvcf2

from parse_variants import parse_variant
from shared import constants, pq_persist
from vrs_src import vrs

logger = logging.getLogger()
logger.setLevel("INFO")


def get_file_name(file_path: str) -> str:
    return file_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def run_vcf_parse(
    vcf_path: str,
    persist_path: str,
    vcf_build: str,
    vrs_id_col: str,
    gene_col: str = constants.UNKNOWN,
    vcf_tbi_path: str | None = None,
    chromosome: str = "",
):
    if gene_col == constants.UNKNOWN:
        logger.info(
            "Gene column not specified. Parsing will still work,"
            "but query functionality will be limited."
        )
    vcf = cyvcf2.VCF(vcf_path)
    if vcf_tbi_path is None:
        logger.info("TBI not specified. Assuming same path as VCF.")
    else:
        vcf.set_index(vcf_tbi_path)
    logger.info(f"Parquets will be persisted to {persist_path}")
    pq_persist.root = persist_path
    vrs_fn = vrs.pick_vrs_id_function(vcf, vrs_id_col)
    parse_variant.parse_variants(
        vcf_path,
        vcf,
        chromosome,
        pq_persist.write_to_local_pq,
        vrs_fn,
        gene_col,
        vcf_build,
    )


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
        help="Optional gene column name.",
    )
    parser.add_argument(
        "--vcf-tbi-path",
        help="Optional VCF index path.",
    )
    parser.add_argument(
        "--chromosome",
        help="Chromosome or range in VCF. Useful for when parsing a whole VCF is too much.",
        default="",
    )

    return parser


def main(argv: list[str] | None = None):
    logging.basicConfig(level=logging.INFO)
    parser = build_parser()
    args = parser.parse_args(argv)
    persist_path = str(pathlib.Path(args.persist_path) / get_file_name(args.vcf_path))
    os.makedirs(persist_path, exist_ok=True)
    run_vcf_parse(
        vcf_path=args.vcf_path,
        persist_path=persist_path,
        vcf_build=args.vcf_build,
        vrs_id_col=args.vrs_id_col,
        gene_col=args.gene_col,
        vcf_tbi_path=args.vcf_tbi_path,
        chromosome=args.chromosome,
    )


if __name__ == "__main__":
    main()
