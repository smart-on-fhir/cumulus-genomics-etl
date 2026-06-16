import re

from cyvcf2 import VCF

from shared.data_types import AnnotationInfoList, AnnotationInfo

CUSTOM_ANNOTATION_REGEXS = {"IHL_ANN": r"(?:Format:\s+)?(\w+)(?=\||$)"}


def parse_vcf_type(vcf: VCF) -> str:
    # If a VCF doesn't have any samples, it's a single sample VCF
    # this is rare in the context of our ETL, since we're dealing with
    # large populations, but it could happen.
    # The only difference in logic is that we create an implicit sample
    # with a sample ID derived from the name of the VCF file.
    return "site_only" if len(vcf.samples) == 0 else "sample"


def parse_annotation_headers(vcf: VCF) -> AnnotationInfoList:
    annotation_infos = AnnotationInfoList()
    for header_item in vcf.header_iter():
        if _safe_header_get(header_item, "HeaderType", "") in ["INFO", "FORMAT"]:
            key = _safe_header_get(header_item, "ID", "__")
            val_type = _safe_header_get(header_item, "Type", "String")
            number = _safe_header_get(header_item, "Number", "1")
            description = _safe_header_get(header_item, "Description", "")
            annotation_infos.add_annotations(
                parse_custom_annotation(key, val_type, number, description)
            )
    return annotation_infos


def parse_custom_annotation(
    key: str, val_type: str, number: str, description: str
) -> list[AnnotationInfo]:
    if key in CUSTOM_ANNOTATION_REGEXS:
        pattern = CUSTOM_ANNOTATION_REGEXS[key]
        return [
            AnnotationInfo(f"{key}__{sub_key}", number, val_type, description)
            for sub_key in re.findall(pattern, description)
        ]

    return [AnnotationInfo(key, number, val_type, description)]


def _safe_header_get(header, key: str, default):
    try:
        return header[key]
    except Exception:
        return default
