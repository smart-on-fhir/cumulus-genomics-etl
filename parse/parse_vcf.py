import logging as ogging
import os
import re
from datetime import datetime

import boto3
from cyvcf2 import VCF
from cyvcf2 import Variant

from data_types import (
    SampleVariantList,
    AnnotationList,
    AnnotationInfo,
    ParsedVariant,
    Batch,
    add_ann_to_batch,
    e_sample_variant_list,
    e_parsed_variant_list,
    e_annotation_list,
    add_pv_to_batch,
    add_sv_to_batch,
    VCFSchemaList,
)
from parse_annotation import process_annotations, annotation_info_to_arrays
from persist import PersistFn

s3 = boto3.client("s3")
logger = ogging.getLogger()
logger.setLevel("INFO")


def batch_process_vcf(
    file_name: str,
    vcf: VCF,
    range_str: str,
    persist_fn: PersistFn,
    persist_header_data: bool = False,
    chunk_size=5000,
) -> list[tuple[str, str]]:
    annotation_meta = _parse_annotation_metadata(vcf)
    logger.info(
        f"Parsed the following annotation metas: {[a.key for a in annotation_meta.values()]}"
    )
    vcf_type = "site_only" if len(vcf.samples) == 0 else "sample"
    logger.info("Processing VCF with %d samples...", len(vcf.samples))
    variant: Variant
    batch: Batch = (
        e_parsed_variant_list(),
        e_sample_variant_list(),
        e_annotation_list(),
    )
    annotation_infos = list(annotation_meta.values())
    for i, variant in enumerate(vcf(range_str)):
        if i % 1000 == 0:
            logger.info("Row %i", i)
        if i % chunk_size == 0:
            chunk_no = int(i / chunk_size)
            _persist_batch(
                persist_fn, batch, range_str + "_" + str(chunk_no), file_name
            )
            batch = (
                e_parsed_variant_list(),
                e_sample_variant_list(),
                e_annotation_list(),
            )
        if vcf_type == "sample":
            pv, sv_list, ann_list = _process_multi_sample_variant(
                variant, vcf, annotation_meta
            )
        else:
            pv, sv_list, ann_list = _process_implicit_sample_variant(
                variant, os.path.basename(file_name), annotation_meta
            )
        if pv is not None:
            add_ann_to_batch(batch, ann_list)
            add_pv_to_batch(batch, pv)
            add_sv_to_batch(batch, sv_list)
    logger.info("Persisting...")
    _persist_batch(persist_fn, batch, range_str + "_0", file_name)
    if persist_header_data:
        samples = _process_all_samples(file_name, vcf, vcf_type)
        vcf_table = _create_vcf(samples, file_name, _parse_reference_genome_build(vcf))
        logger.info("Persisting VCF")
        persist_fn(vcf_table, "vcf", range_str, file_name)
        logger.info(f"Persisting {len(annotation_infos)} annotation infos")
        persist_fn(
            annotation_info_to_arrays(annotation_infos),
            "annotation_info",
            range_str,
            file_name,
        )
        logger.info("Done parsing VCF, returning samples")
        return samples
    logger.info("Done parsing VCF. Return no samples.")
    return []


def _create_vcf(
    samples: list[tuple[str, str]], file_name: str, build: str
) -> VCFSchemaList:
    samples = [s[0] for s in samples]
    return ([file_name], [datetime.now()], [build], [samples])


def _process_all_samples(
    file_name: str, vcf: VCF, vcf_type: str
) -> list[tuple[str, str]]:
    build = _parse_reference_genome_build(vcf)
    if vcf_type == "sample":
        samples = [_process_sample(s, build) for s in vcf.samples]
    else:
        samples = [_process_sample(os.path.basename(file_name), build)]
    return samples


def _persist_batch(persist_fn: PersistFn, batch: Batch, range_str: str, vcf: str):
    logger.info("Persisting variants")
    persist_fn(batch[0], "variant", range_str, vcf)
    logger.info("Persisting annotations")
    persist_fn(batch[2], "annotation", range_str, vcf)
    logger.info("Persisting sample variants")
    persist_fn(batch[1], "sample_variant", range_str, vcf)
    logger.info("Done persisting batch. Resetting accumulator objects")


def _process_multi_sample_variant(
    variant: Variant, vcf: VCF, meta: dict[str, AnnotationInfo]
) -> tuple[ParsedVariant | None, SampleVariantList, AnnotationList]:
    proc_variant: ParsedVariant = (
        variant.CHROM,
        variant.POS,
        variant.REF,
        variant.ALT,
        f"{variant.CHROM}-{variant.POS}-{variant.REF}-{':'.join(variant.ALT)}",
    )
    annotations = process_annotations(variant, proc_variant, meta)
    sample_variants: SampleVariantList = e_sample_variant_list()
    for geno, smpl in zip(variant.genotypes, vcf.samples):
        if not _no_coverage(geno):
            sv_to_add: SampleVariantList = _build_sample_var(
                proc_variant[4], geno, smpl
            )
            for i, val in enumerate(sv_to_add):
                sample_variants[i].extend(val)
    if len(sample_variants[0]) > 0:
        return proc_variant, sample_variants, annotations
    else:
        logger.warning(f"Found no variants for row {proc_variant[4]}")
        return None, e_sample_variant_list(), e_annotation_list()


def _no_coverage(geno) -> bool:
    return geno[0] == -1 and geno[1] == -1


def _process_implicit_sample_variant(
    variant: Variant, sample_id: str, meta: dict[str, AnnotationInfo]
) -> tuple[ParsedVariant | None, SampleVariantList, AnnotationList]:
    proc_variant: ParsedVariant = (
        variant.CHROM,
        variant.POS,
        variant.REF,
        variant.ALT,
        f"{variant.CHROM}-{variant.POS}-{variant.REF}-{':'.join(variant.ALT)}",
    )
    annotations = process_annotations(variant, proc_variant, meta)
    if variant.genotype is None:
        try:
            genotype = variant.INFO["GT"].split("/")
            if genotype == [".", "."]:
                return None, e_sample_variant_list(), e_annotation_list()
            genotype = [int(genotype[0]), int(genotype[1])]
        except Exception:
            # fallback, let's not toss the GT entirely
            genotype = (1, 1)
    else:
        genotype = variant.genotype
    sample_variants: SampleVariantList = (
        e_sample_variant_list()
        if genotype[0] == -1 and genotype[1] == -1
        else _build_sample_var(proc_variant[4], genotype, sample_id)
    )
    if len(sample_variants) > 0:
        return proc_variant, sample_variants, annotations
    else:
        logger.warning(f"Found no variants for row {proc_variant[4]}")
        return None, e_sample_variant_list(), e_annotation_list()


def _safe_header_get(header, key: str, default):
    try:
        return header[key]
    except Exception:
        return default


def _parse_annotation_metadata(vcf: VCF) -> dict[str, AnnotationInfo]:
    metadata = {}
    for header_item in vcf.header_iter():
        if _safe_header_get(header_item, "HeaderType", "") in ["INFO", "FORMAT"]:
            key = _safe_header_get(header_item, "ID", "__")
            val_type = _safe_header_get(header_item, "Type", "String")
            number = _safe_header_get(header_item, "Number", "1")
            description = _safe_header_get(header_item, "Description", "")
            metadata[key] = AnnotationInfo(key, number, val_type, description)
    return metadata


def _build_sample_var(locus: str, genotype, sample: str) -> SampleVariantList:
    return (
        [locus],
        [_clean_genotype(genotype[0])],
        [_clean_genotype(genotype[1])],
        [sample],
    )


def _clean_genotype(genotype_half) -> int:
    if type(genotype_half) is int:
        return genotype_half
    elif type(genotype_half) is bool:
        return 1 if genotype_half else 0
    else:
        logger.error(f"Bad value for genotype: {genotype_half}")
        return 0


def _parse_reference_genome_build(vcf: VCF) -> str:
    build_pattern = r"(GRCh|hg|b|ncbi)(\d+)"
    fallback_pattern = r"(reference|assembly)=(.*)$"
    line: str
    for line in vcf.raw_header.split("\n"):
        if line.startswith("##") and (
            "reference" in line.lower() or "assembly" in line.lower()
        ):
            match = re.search(build_pattern, line, re.IGNORECASE)
            fallback = re.search(fallback_pattern, line, re.IGNORECASE)
            if match:
                return f"{match.group(1)}{match.group(2)}"
            elif fallback:
                logger.warning(
                    f"Found ref/asm but reference genome {fallback.group(2)} was not recognized"
                )
                return fallback.group(2)
            else:
                logger.warning(
                    f"Found ref/asm, but could not parse reference from it: {line}"
                )
    logger.warning("Unable to parse build")
    return "unknown"


def _process_sample(sample_id: str, build: str) -> tuple[str, str]:
    return sample_id, build
