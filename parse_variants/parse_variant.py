import asyncio
import functools
import logging
import os
import time
from urllib import parse

import boto3
import cyvcf2

from parse_variants import parse_annotation
from shared import (
    constants,
    data_types,
    iceberg_persist,
    parse_annotation_headers,
    rich_cli,
)

s3 = boto3.client("s3")
logger = logging.getLogger()
logger.setLevel("INFO")

# Determined via trial and error.
# Larger sizes = OOM
# Smaller sizes = less efficient IO
# If we encounter more monster VCFs, this might need to become configurable
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE_ROWS", "700"))
SEQ_REPO_DIR = os.environ.get("SEQ_REPO_DIR", "./preprocessing/seqrepo/master/")
CORE_COUNT: int = os.cpu_count() if os.cpu_count() is not None else 8
PERSIST_BATCH_SEMAPHORE = asyncio.Semaphore(CORE_COUNT)
NO_CALL_STR = "-1/-1"


def parse_variants(
    file_name: str,
    vcf: cyvcf2.VCF,
    range_str: str,
    persist_fn: iceberg_persist.PersistFn,
    # VRS ID is a universal identifier for a variant.
    # You can read about it here: https://www.ga4gh.org/product/variation-representation/
    # tl;dr: it's a hash of the coordinates and reference genome
    vrs_id_column: str,
    gene_column: str,
    total_variants: int,
) -> None:
    rich_cli.debug(f"{CHUNK_SIZE=}, {CORE_COUNT=}")
    vcf_type = parse_annotation_headers.parse_vcf_type(vcf)
    rich_cli.debug(f"Processing VCF with {len(vcf.samples)} samples...")
    variants_progress = rich_cli.init_progress(f"Parsing {range_str}", total_variants)
    variants_task_id = next(
        task.id
        for task in variants_progress.tasks
        if task.description == f"Parsing {range_str}"
    )

    headers = parse_annotation_headers.parse_annotation_headers(vcf)
    meta = parse_annotation_headers.create_annotation_meta_map(headers)
    sub_meta = parse_annotation_headers.create_sub_annotation_meta_map(headers)

    variant: cyvcf2.Variant
    batch = data_types.Batch()
    start_time = time.time_ns()
    for i, variant in enumerate(vcf(range_str) if range_str else vcf):
        if i % CHUNK_SIZE == 0:
            variants_progress.advance(variants_task_id, advance=CHUNK_SIZE)
            if variants_progress.finished:
                variants_progress.stop()
            finish_time = time.time_ns()
            row_time = (finish_time - start_time) / CHUNK_SIZE
            start_time = finish_time
            chunk_no = int(i / CHUNK_SIZE)
            rich_cli.debug(
                f"Adding chunk {range_str=} {chunk_no=} to queue. {row_time=}ns"
            )
            persist_batch(
                persist_fn, batch, range_str + "_" + str(chunk_no + 1), file_name
            )
            batch = data_types.Batch()
        vrs_id = get_vrs_id(variant, vrs_id_column)
        if vcf_type == "sample":
            _process_multi_sample_variant(
                variant, vcf, batch, meta, sub_meta, vrs_id, gene_column
            )
        else:
            _process_implicit_sample_variant(
                variant,
                0,
                batch,
                meta,
                sub_meta,
                vrs_id,
                gene_column,
            )
    persist_batch(persist_fn, batch, range_str + "_0", file_name)
    rich_cli.debug("All persist tasks done! Exiting.")


def get_vrs_id(variant: cyvcf2.Variant, key: str) -> str:
    vrs_id = variant.INFO.get(key)
    if vrs_id is None:
        logger.warning(f"VRS ID not found for variant {variant.CHROM}:{variant.POS}")
        return "NOT FOUND"
    return parse.unquote(vrs_id)


def persist_batch(
    persist_fn: iceberg_persist.PersistFn,
    batch: data_types.Batch,
    range_str: str,
    vcf: str,
):
    rich_cli.debug("Persisting variants")
    persist_fn(batch.parsed_variants, range_str, vcf)
    rich_cli.debug("Persisting annotations")
    persist_fn(batch.annotations, range_str, vcf)
    rich_cli.debug("Persisting sample variants")
    persist_fn(batch.sample_variants, range_str, vcf)
    rich_cli.debug(f"Done persisting batch {range_str=}")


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
    #     chromosome start ref alt <some boring stuff> 0/0 1/1 0/1 1/1 0/1 0/0 0/0 0/0 ...etc
    # we're taking all those unique alleles, and for each, listing the samples for that allele
    genotypes: dict[str, list[int]] = {}  # genotype -> list[sample_id]
    # Rather than mapping to the actual ID, we map to the index within the list of sample ids
    # Having a consistent width, numeric type helps a lot later with searching within
    # These sample ID lists
    for sample_id_idx, geno in enumerate(variant.genotypes):
        if geno[0] == 0 and geno[1] == 0:
            # The most common genotype for any variant by far is the wild type (0/0)
            # This means the sample matches the reference genome in this location.
            # By dropping these on the floor and recording ALL other genotypes (even no call)
            # we save a ton of space, and get much smaller sample_id arrays
            continue
        geno_str = (
            NO_CALL_STR
            if _no_coverage(geno)
            else format_genotype_from_alleles(geno[0], geno[1])
        )
        if geno_str not in genotypes:
            genotypes[geno_str] = [sample_id_idx]
        else:
            genotypes[geno_str].append(sample_id_idx)
    # This is unlikely to happen, but you could have a row where every sample is marked as wild type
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
        values = selected_annotations[key].val_arr_str
        return ", ".join([v for v in values if v is not None])
    else:
        return constants.UNKNOWN


def _no_coverage(geno) -> bool:
    return geno[0] == -1 and geno[1] == -1 or geno[0] == "." and geno[1] == "."


def _process_implicit_sample_variant(
    variant: cyvcf2.Variant,
    sample_id_index: int,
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
        genotype = format_genotype(variant.INFO["GT"])
    else:
        genotype = format_genotype_from_alleles(
            variant.genotype[0], variant.genotype[1]
        )

    if genotype == "0/0":
        # The most common genotype for any variant by far is the wild type (0/0)
        # This means the sample matches the reference genome in this location.
        # By dropping these on the floor and recording ALL other genotypes (even no call)
        # we save a ton of space, and get much smaller sample_id arrays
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
        batch.sample_variants.add_row((vrs_id, genotype, [sample_id_index]))
        batch.parsed_variants.add_row(proc_variant)


@functools.cache
def format_genotype(genotype: str) -> str:
    return genotype.replace(".", "-1")


@functools.cache
def format_genotype_from_alleles(first, second) -> str:
    return f"{first}/{second}"
