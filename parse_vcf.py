import logging
import os
import re
from datetime import datetime

import boto3
from cyvcf2 import VCF
from cyvcf2 import Variant

from data_types import Sample, ParsedVariant, SampleVariant, Annotation, AnnotationInfo

s3 = boto3.client("s3")
logger = logging.getLogger()
logger.setLevel("INFO")

def batch_process_vcf(file_name: str, batch_size: int, persist_fn) -> list[Sample]:
    vcf = VCF(file_name)
    annotation_meta = _parse_annotation_metadata(vcf)
    build = _parse_reference_genome_build(vcf)
    vcf_type = 'site_only' if len(vcf.samples) == 0 else 'sample'
    logger.info('Processing VCF with %d samples...', len(vcf.samples))
    variant: Variant
    variants = []
    sample_variants = []
    annotations = []
    annotation_infos = list(annotation_meta.values())
    if vcf_type == 'sample':
        samples = [_process_sample(s, build) for s in vcf.samples]
    else:
        samples = [_process_sample(os.path.basename(file_name), build)]
    for i, variant in enumerate(vcf):
        if (i + 1) % batch_size == 0:
            logger.info(f'Persisting batch {int(i / batch_size)}...')
            _persist_batch(annotations, persist_fn, sample_variants, variants)
            variants = []
            sample_variants = []
            annotations = []
        if i % 1000 == 0: logger.info("Row %i", i)
        if vcf_type == 'sample':
            parsed_variant, smpl_vars, _annotations = _process_multi_sample_variant(variant, vcf, annotation_meta)
        else:
            parsed_variant, smpl_vars, _annotations = _process_implicit_sample_variant(variant, samples[0].identifier,annotation_meta)
        if parsed_variant is not None:
            variants.append(parsed_variant)
            sample_variants.extend(smpl_vars)
            annotations.extend(_annotations)
    logger.info('Persisting final batch')
    _persist_batch(annotations, persist_fn, sample_variants, variants)
    logger.info(f'Persisting annotation len {annotation_infos} info columns')
    persist_fn(annotation_infos)
    logger.info('Done parsing VCF, returning samples')
    return samples


def _persist_batch(annotations: list[Annotation], persist_fn, sample_variants: list[SampleVariant], variants: list[Variant]):
    logger.info(f'Persisting {len(variants)} variants')
    persist_fn(variants)
    logger.info(f'Persisting {len(annotations)} annotations')
    persist_fn(annotations)
    logger.info(f'Persisting {len(sample_variants)} sample variants')
    persist_fn(sample_variants)
    logger.info('Done persisting batch. Resetting accumulator objects')

def _parse_reference_genome_build(vcf: VCF) -> str:
    build_pattern = r'(GRCh|hg|b|ncbi)(\d+)'
    fallback_pattern = r'(reference|assembly)=(.*)$'
    line: str
    for line in vcf.raw_header.split('\n'):
        if line.startswith('##') and ('reference' in line.lower() or 'assembly' in line.lower()):
            match = re.search(build_pattern, line, re.IGNORECASE)
            fallback = re.search(fallback_pattern, line, re.IGNORECASE)
            if match:
                return f'{match.group(1)}{match.group(2)}'
            elif fallback:
                logger.warning(f'Found ref/asm but reference genome {fallback.group(2)} was not recognized')
                return fallback.group(2)
            else:
                logger.warning(f'Found ref/asm, but could not parse reference from it: {line}')
    logger.warning('Unable to parse build')
    return 'unknown'

def _process_sample(sample_id: str, build: str) -> Sample:
    return Sample(sample_id, datetime.today(), build)

def _process_multi_sample_variant(variant: Variant, vcf: VCF, meta: dict[str, AnnotationInfo]) -> tuple[ParsedVariant | None, list[SampleVariant], list[Annotation]]:
    proc_variant = ParsedVariant(variant.CHROM, variant.POS, variant.REF, variant.ALT, f"{variant.CHROM}-{variant.POS}-{variant.REF}")
    annotations = _process_annotations(variant, proc_variant, meta)
    sample_variants = [_build_sample_var(proc_variant, geno, smpl) for geno, smpl in zip(variant.genotypes, vcf.samples) if not __no_coverage(geno)]
    if len(sample_variants) > 0:
        return proc_variant, sample_variants, annotations
    else:
        logger.warning(f'Found no variants for row {proc_variant.locus}')
        return None, [], []


def __no_coverage(geno) -> bool:
    return geno[0] == -1 and geno[1] == -1

def _process_implicit_sample_variant(variant: Variant, sample_id: str, meta: dict[str, AnnotationInfo]) -> tuple[ParsedVariant | None, list[SampleVariant], list[Annotation]]:
    proc_variant = ParsedVariant(variant.CHROM, variant.POS, variant.REF, variant.ALT, f"{variant.CHROM}-{variant.POS}-{variant.REF}")
    annotations = _process_annotations(variant, proc_variant, meta)
    if variant.genotype is None:
        try:
            genotype = variant.INFO['GT'].split('/')
            genotype = (-1, -1) if genotype == ['.', '.'] else [int(genotype[0]), int(genotype[1])]
        except:
            # fallback, let's not toss the GT entirely
            genotype = (1, 1)
    else:
        genotype = variant.genotype
    sample_variants = [] if genotype[0] == -1 and genotype[1] == -1 else [_build_sample_var(proc_variant, genotype, sample_id)]
    if len(sample_variants) > 0:
        return proc_variant, sample_variants, annotations
    else:
        logger.warning(f'Found no variants for row {proc_variant.locus}')
        return None, [], []

def _safe_header_get(header, key: str, default):
    try:
        return header[key]
    except:
        return default

def _parse_annotation_metadata(vcf: VCF) -> dict[str, AnnotationInfo]:
    metadata = {}
    for header_item in vcf.header_iter():
        if _safe_header_get(header_item, 'HeaderType', '') in ['INFO', 'FORMAT']:
            key = _safe_header_get(header_item, 'ID', '__')
            val_type = _safe_header_get(header_item, 'Type', 'String')
            number = _safe_header_get(header_item, 'Number', '1')
            description = _safe_header_get(header_item, 'Description', '')
            metadata[key] = AnnotationInfo(key, number, val_type, description)
    return metadata

def _build_sample_var(coordinate: ParsedVariant, genotype, sample: str) -> SampleVariant:
    return SampleVariant(coordinate.locus, genotype[0], genotype[1], sample)

def _process_annotations(variant: Variant, coordinate: ParsedVariant, meta: dict[str, AnnotationInfo]) -> list[Annotation]:
    default = AnnotationInfo('__', '1', 'String', '')
    return [Annotation(
        coordinate.locus,
        annotation[0],
        annotation[1],
        meta.get(annotation[0], default).val_type,
        meta.get(annotation[0], default).number
    ) for annotation in variant.INFO]