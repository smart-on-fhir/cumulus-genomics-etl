import datetime
import logging
import os
import re

import cyvcf2

from shared import data_types, parse_annotation_headers, persist

logger = logging.getLogger()
logger.setLevel("INFO")


def parse_vcf_headers(
    vcf_file_key: str, vcf: cyvcf2.VCF, persist_fn: persist.PersistFn
) -> list[data_types.SampleShell]:
    vcf_type = parse_annotation_headers.parse_vcf_type(vcf)
    samples = _process_all_samples(vcf_file_key, vcf, vcf_type)
    vcf_table = _create_vcf(samples, vcf_file_key, parse_reference_genome_build(vcf))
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
    vcf_file_key: str, vcf: cyvcf2.VCF, vcf_type: str
) -> list[data_types.SampleShell]:
    build = parse_reference_genome_build(vcf)
    vcf_name = os.path.basename(vcf_file_key)
    if vcf_type == "sample":
        samples = [data_types.SampleShell(s, build, vcf_name) for s in vcf.samples]
    else:
        samples = [data_types.SampleShell(vcf_name, build, vcf_name)]
    return samples


# This is a messy function because there is no standard for declaring the reference genome
# used in a cyvcf2.VCF. That information is almost always included, but not in a standardized way
def parse_reference_genome_build(vcf: cyvcf2.VCF) -> str:
    # Roughly, we are looking for a string that looks like a reference genome
    build_pattern = r"(GRCh|hg|ncbi)(\d+)"
    # If we don't find that, we're looking for something talking about a reference genome
    fallback_pattern = r"(reference|assembly)=(.*)$"
    line: str
    for line in vcf.raw_header.split("\n"):
        if (
            line.startswith("##")
            # These are comments that declare what portions of a genome are covered by the
            # the sequencing used. They often contain strings that look like a reference genome
            # but we don't want to use them
            and not line.startswith("##contig")
            and ("reference" in line.lower() or "assembly" in line.lower())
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
