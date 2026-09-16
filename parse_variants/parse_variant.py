import logging
import os

import boto3
import cyvcf2
from biocommons import seqrepo

from parse_variants import parse_annotation
from shared import constants, data_types, iceberg_persist, parse_annotation_headers
from vrs_src import vrs

s3 = boto3.client("s3")
logger = logging.getLogger()
logger.setLevel("INFO")

# Determined via trial and error.
# Larger sizes = OOM
# Smaller sizes = less efficient IO
# If we encounter more monster VCFs, this might need to become configurable
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE_ROWS", "700"))
SEQ_REPO_DIR = os.environ.get("SEQ_REPO_DIR", "./vrs_src/seqrepo/master/")


def parse_variants(
    file_name: str,
    vcf: cyvcf2.VCF,
    range_str: str,
    persist_fn: iceberg_persist.PersistFn,
    # VRS ID is a universal identifier for a variant.
    # You can read about it here: https://www.ga4gh.org/product/variation-representation/
    # tl;dr: it's a hash of the coordinates and reference genome
    vrs_id_fn: vrs.VrsCalcFn,
    gene_column: str,
    build: str,
) -> None:
    vcf_type = parse_annotation_headers.parse_vcf_type(vcf)
    logger.info("Processing VCF with %d samples...", len(vcf.samples))

    headers = parse_annotation_headers.parse_annotation_headers(vcf)
    meta = parse_annotation_headers.create_annotation_meta_map(headers)
    sub_meta = parse_annotation_headers.create_sub_annotation_meta_map(headers)
    sr = seqrepo.SeqRepo(SEQ_REPO_DIR)

    variant: cyvcf2.Variant
    batch = data_types.Batch()
    for i, variant in enumerate(vcf(range_str) if range_str else vcf):
        if i % 1000 == 0:
            logger.info("Row %i", i)
        if i % CHUNK_SIZE == 0:
            chunk_no = int(i / CHUNK_SIZE)
            _persist_batch(
                persist_fn,
                batch,
                range_str + "_" + str(chunk_no),
                file_name,
            )
            batch = data_types.Batch()
        vrs_id = vrs_id_fn(variant, build, sr)
        if vcf_type == "sample":
            _process_multi_sample_variant(
                variant, vcf, batch, meta, sub_meta, vrs_id, gene_column
            )
        else:
            _process_implicit_sample_variant(
                variant,
                os.path.basename(file_name),
                batch,
                meta,
                sub_meta,
                vrs_id,
                gene_column,
            )
    logger.info("Persisting...")
    _persist_batch(persist_fn, batch, range_str + "_0", file_name)


def _persist_batch(
    persist_fn: iceberg_persist.PersistFn,
    batch: data_types.Batch,
    range_str: str,
    vcf: str,
):
    logger.info("Persisting variants")
    persist_fn(batch.parsed_variants, range_str, vcf)
    logger.info("Persisting annotations")
    persist_fn(batch.annotations, range_str, vcf)
    logger.info("Persisting sample variants")
    persist_fn(batch.sample_variants, range_str, vcf)
    logger.info("Done persisting batch. Resetting accumulator objects")


def _process_multi_sample_variant(
    variant: cyvcf2.Variant,
    vcf: cyvcf2.VCF,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    vrs_id: str,
    gene_col: str,
):
    # a genotype is your mom and dad's allele, separated by a slash
    # alleles are represented using their index number, with 0 being the reference allele, 1 being the first alt
    # so 0/0 means both your mom and dad have the reference base pair at this location
    # a vcf row looks like this:
    #     chrmosome start ref alt <some boring stuff> 0/0 1/1 0/1 1/1 0/1 0/0 0/0 0/0 ...etc
    # we're taking all those unique alleles, and for each, listing the samples for that allele
    genotypes: dict[str, list[str]] = {}  # genotype -> list[sample_id]
    for geno, smpl in zip(variant.genotypes, vcf.samples):
        geno_str = format_genotype(geno)
        if not _no_coverage(geno):
            if geno_str not in genotypes:
                genotypes[geno_str] = [smpl]
            else:
                genotypes[geno_str].append(smpl)
    # This is unlikely to happen, but you could have a row where every sample is marked as no call
    # we drop that entirely
    if len(genotypes) > 0:
        for geno, samples in genotypes.items():
            batch.sample_variants.add_row((vrs_id, geno, samples))
        selected_annotations = parse_annotation.process_annotations(
            variant, vrs_id, batch, meta, sub_meta, [gene_col]
        )
        gene = safe_get_annotation_str(selected_annotations, gene_col)
        proc_variant = (
            variant.CHROM,
            variant.POS,
            variant.REF,
            variant.ALT,
            vrs_id,
            gene,
        )
        batch.parsed_variants.add_row(proc_variant)
    else:
        logger.warning(f"Found no variants for row {vrs_id}")


def safe_get_annotation_str(
    selected_annotations: dict[str, data_types.Annotation | None], key: str
) -> str:
    if key in selected_annotations and selected_annotations[key] is not None:
        values = selected_annotations[key].val_arr_str + [
            selected_annotations[key].val_str
        ]
        return ", ".join([v for v in values if v is not None])
    else:
        logger.warning("Gene annotation not found")
        return constants.UNKNOWN


def _no_coverage(geno) -> bool:
    return geno[0] == -1 and geno[1] == -1 or geno[0] == "." and geno[1] == "."


def _process_implicit_sample_variant(
    variant: cyvcf2.Variant,
    sample_id: str,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    vrs_id: str,
    gene_col: str,
):
    # An allele is a version of a gene, or sequence of DNA
    #
    # A genotype is expressed as <number>/<number>. The first number is your left strand of DNA, the second the right
    # (think mom/dad). The numbers are the index of the allele present on that strand. 0 refers to the
    # reference allele, numbers 1+ refer to the various alternate alleles declared on that line of the VCF
    # There are some exceptions, namely no coverage and no call.
    # No coverage is when the sequencer did not read that region of DNA. Represented as ./.
    # No call is when the sequencer did cover that region, but there was enough noise in the reads that no
    # single call could be made. Represented as ./. as well.
    # I think this happens more often with tumor samples, where you have less of a mutational monoculture
    # In both cases, we are throwing those calls on the floor.
    if variant.genotype is None:
        try:
            genotype = variant.INFO["GT"].split("/")
            if genotype == [".", "."]:  # this is another way of indicating no coverage
                genotype = [-1, -1]
            genotype = [int(genotype[0]), int(genotype[1])]
        except Exception:
            # fallback, let's not toss the GT entirely
            genotype = (1, 1)
    else:
        genotype = variant.genotype

    if _no_coverage(genotype):
        return
    else:
        selected_annotations = parse_annotation.process_annotations(
            variant, vrs_id, batch, meta, sub_meta, [gene_col]
        )
        gene = safe_get_annotation_str(selected_annotations, gene_col)
        proc_variant = (
            variant.CHROM,
            variant.POS,
            variant.REF,
            variant.ALT,
            vrs_id,
            gene,
        )
        batch.sample_variants.add_row((vrs_id, format_genotype(genotype), [sample_id]))
        batch.parsed_variants.add_row(proc_variant)


def format_genotype(genotype) -> str:
    return f"{_clean_genotype(genotype[0])}/{_clean_genotype(genotype[1])}"


def _clean_genotype(genotype_half) -> int:
    if type(genotype_half) is int:
        return genotype_half
    # I had some really wonky VCFs where the calls were reading as booleans. This is the fix
    elif type(genotype_half) is bool:
        return 1 if genotype_half else 0
    else:
        logger.error(f"Bad value for genotype: {genotype_half}")
        return 0
