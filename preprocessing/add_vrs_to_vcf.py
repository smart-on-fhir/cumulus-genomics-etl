import argparse

import pysam
from biocommons.seqrepo import SeqRepo

from preprocessing import vrs


def add_info_tag(
    vcf_path: str,
    vcf_build: str,
    info_tag: str,
    seqrepo_path: str,
    output_path: str | None,
):
    out_path = get_output_file_name(vcf_path, output_path)
    in_vcf = pysam.VariantFile(vcf_path)

    in_vcf.header.info.add(
        info_tag, number="1", type="String", description="GA4GH VRS Allele id"
    )
    out_vcf = pysam.VariantFile(out_path, "wz", header=in_vcf.header)
    seq = SeqRepo(seqrepo_path, writeable=False)
    for i, var in enumerate(in_vcf):
        if var.ref is None or var.alts is None or len(var.alts) == 0:
            vrs_id = "Unknown"
        else:
            vrs_id = vrs.calculate_vrs_id_from_raw(
                var.chrom, var.start, var.ref, var.alts[0], vcf_build, seq
            )
        # Example logic: assign your value (or incorporate build context)
        var.info[info_tag] = vrs_id
        out_vcf.write(var)
        if i % 10000 == 0:
            print(f"{i} rows processed...")

    in_vcf.close()
    out_vcf.close()

    # Create tabix index for the output file
    pysam.tabix_index(out_path, preset="vcf", force=True)
    print(f"Successfully processed {vcf_path} (Build: {vcf_build}) -> {out_path}")


def get_output_file_name(vcf_path: str, output_path: str | None) -> str:
    if output_path:
        return output_path
    if vcf_path.endswith(".vcf.gz"):
        return vcf_path.replace(".vcf.gz", ".annotated.vcf.gz")
    elif vcf_path.endswith(".vcf"):
        return vcf_path.replace(".vcf", ".annotated.vcf.gz")
    else:
        return f"{vcf_path}.annotated.vcf.gz"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Add a new INFO tag to an existing VCF file."
    )
    parser.add_argument(
        "--vcf",
        required=True,
        help="Path to the target input VCF file (.vcf or .vcf.gz)",
    )
    parser.add_argument(
        "--vcf-build",
        required=True,
        type=str,
        help="Genomic build version (e.g., GRCh38, hg19)",
    )
    # Optional flag argument
    parser.add_argument(
        "--info-header",
        default="IHL_VRS",
        help="Name of the INFO header tag to add (default: IHL_VRS)",
    )
    parser.add_argument(
        "--seq-repo-path",
        default="/usr/local/share/seqrepo/",
        help="Path for seqrepo database.",
    )
    parser.add_argument(
        "--output",
        required=False,
        help="The output file path for the annotated VCF. If not provided, a default name will be generated.",
    )

    args = parser.parse_args()
    print(f"Adding VRS ids to VCF {args.vcf} with column name {args.info_header}")
    print(
        f"VRS ids will be calculated for build {args.vcf_build} using seqrepo db {args.seq_repo_path}"
    )
    add_info_tag(
        args.vcf, args.vcf_build, args.info_header, args.seq_repo_path, args.output
    )
