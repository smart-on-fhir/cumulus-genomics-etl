import logging
import os

import boto3
import cyvcf2

from shared import data_types
import parse_annotation
from shared import parse_annotation_headers
from shared import persist

s3 = boto3.client("s3")
logger = logging.getLogger()
logger.setLevel("INFO")

CHUNK_SIZE = 5000
VRS_ID_COL = os.environ.get("VRS_ID_COL", "IHL_VRS")
GENE_COL = os.environ.get("GENE_COL", "IHL_ANN")


def batch_process_vcf(
    file_name: str,
    vcf: cyvcf2.VCF,
    range_str: str,
    persist_fn: persist.PersistFn,
) -> None:
    vcf_type = parse_annotation_headers.parse_vcf_type(vcf)
    logger.info("Processing VCF with %d samples...", len(vcf.samples))

    headers = parse_annotation_headers.parse_annotation_headers(vcf)
    meta = parse_annotation_headers.create_meta_map(headers)
    sub_meta = parse_annotation_headers.create_sub_annotation_meta_map(headers)

    if VRS_ID_COL not in meta:
        logger.error(f"VRS ID column {VRS_ID_COL} not found in VCF INFO headers")
        return
    variant: cyvcf2.Variant
    batch = data_types.Batch()
    for i, variant in enumerate(vcf(range_str)):
        if i % 1000 == 0:
            logger.info("Row %i", i)
        if i % CHUNK_SIZE == 0:
            chunk_no = int(i / CHUNK_SIZE)
            _persist_batch(
                persist_fn, batch, range_str + "_" + str(chunk_no), file_name
            )
        vrs_id = parse_annotation.get_vrs_id(variant, VRS_ID_COL)
        if vcf_type == "sample":
            _process_multi_sample_variant(variant, vcf, batch, meta, sub_meta, vrs_id)
        else:
            _process_implicit_sample_variant(
                variant, os.path.basename(file_name), batch, meta, sub_meta, vrs_id
            )
    logger.info("Persisting...")
    _persist_batch(persist_fn, batch, range_str + "_0", file_name)


def _persist_batch(
    persist_fn: persist.PersistFn, batch: data_types.Batch, range_str: str, vcf: str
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
):
    added_variants = False
    for geno, smpl in zip(variant.genotypes, vcf.samples):
        if not _no_coverage(geno):
            sv_to_add = _build_sample_var(vrs_id, geno, smpl)
            batch.sample_variants.add_row(sv_to_add)
            added_variants = True
    if added_variants:
        selected_annotations = parse_annotation.process_annotations(
            variant, vrs_id, batch, meta, sub_meta, ["IHL_GENE"]
        )
        gene = safe_get_gene(selected_annotations)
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


def safe_get_gene(
    selected_annotations: tuple[data_types.Annotation | None, ...],
) -> str:
    if selected_annotations[0]:
        return selected_annotations[0].val_str
    else:
        logger.warning("Gene annotation not found")
        return "UNKNOWN"


def _no_coverage(geno) -> bool:
    return geno[0] == -1 and geno[1] == -1


def _process_implicit_sample_variant(
    variant: cyvcf2.Variant,
    sample_id: str,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    vrs_id: str,
):
    if variant.genotype is None:
        try:
            genotype = variant.INFO["GT"].split("/")
            if genotype == [".", "."]:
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
            variant, vrs_id, batch, meta, sub_meta, ["IHL_GENE"]
        )
        gene = safe_get_gene(selected_annotations)
        proc_variant = (
            variant.CHROM,
            variant.POS,
            variant.REF,
            variant.ALT,
            vrs_id,
            gene,
        )
        batch.sample_variants.add_row(_build_sample_var(vrs_id, genotype, sample_id))
        batch.parsed_variants.add_row(proc_variant)


def _build_sample_var(vrs_id: str, genotype, sample: str) -> tuple:
    return vrs_id, _clean_genotype(genotype[0]), _clean_genotype(genotype[1]), sample


def _clean_genotype(genotype_half) -> int:
    if type(genotype_half) is int:
        return genotype_half
    elif type(genotype_half) is bool:
        return 1 if genotype_half else 0
    else:
        logger.error(f"Bad value for genotype: {genotype_half}")
        return 0
