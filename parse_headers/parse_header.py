import datetime
import logging
import os

import cyvcf2

from shared import data_types, iceberg_persist, parse_annotation_headers

logger = logging.getLogger()
logger.setLevel("INFO")


def parse_vcf_headers(
    vcf_file_key: str,
    vcf: cyvcf2.VCF,
    persist_fn: iceberg_persist.PersistFn,
    build: str,
) -> list[data_types.SampleShell]:
    vcf_type = parse_annotation_headers.parse_vcf_type(vcf)
    samples = _process_all_samples(vcf_file_key, vcf, vcf_type, build)
    vcf_table = _create_vcf(samples, vcf_file_key, build)
    annotation_infos = parse_annotation_headers.parse_annotation_headers(vcf)
    logger.info("Persisting VCF")
    persist_fn(vcf_table, "headers", vcf_file_key)
    logger.info(f"Persisting {len(annotation_infos)} annotation infos")
    persist_fn(annotation_infos, "header", vcf_file_key)
    logger.info("Done parsing cyvcf2.VCF, returning samples")
    return samples


def _create_vcf(
    samples: list[data_types.SampleShell], file_name: str, build: str
) -> data_types.VCFList:
    sample_ids = [s.sample_id for s in samples]
    return data_types.VCFList(
        [file_name], [datetime.datetime.now(datetime.UTC)], [build], [sample_ids]
    )


def _process_all_samples(
    vcf_file_key: str, vcf: cyvcf2.VCF, vcf_type: str, build: str
) -> list[data_types.SampleShell]:
    vcf_name = os.path.basename(vcf_file_key)
    if vcf_type == "sample":
        samples = [data_types.SampleShell(s, build, vcf_name) for s in vcf.samples]
    else:
        samples = [data_types.SampleShell(vcf_name, build, vcf_name)]
    return samples
