import dataclasses
import re

import cyvcf2

from shared import data_types


@dataclasses.dataclass
class CustomAnnotation:
    header_regex: str
    delimiter: str
    parent_key: str


CUSTOM_ANNOTATIONS = {
    "IHL_ANN": CustomAnnotation(r"(?:Format:\s+)?(\w+)(?=\||$)", "|", "IHL_ANN"),
    "CSQ": CustomAnnotation(r"(?:Format:\s+)?(\w+)(?=\||$)", "|", "CSQ"),
}
SUB_ANNOTAION_DELIMITER = "__"


def parse_vcf_type(vcf: cyvcf2.VCF) -> str:
    # If a VCF doesn't have any samples, it's a single sample VCF
    # this is rare in the context of our ETL, since we're dealing with
    # large populations, but it could happen.
    # The only difference in logic is that we create an implicit sample
    # with a sample ID derived from the name of the VCF file.
    return "site_only" if len(vcf.samples) == 0 else "sample"


def parse_annotation_headers(vcf: cyvcf2.VCF) -> data_types.AnnotationInfoList:
    annotation_infos = data_types.AnnotationInfoList()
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
) -> list[data_types.AnnotationInfo]:
    if key in CUSTOM_ANNOTATIONS:
        pattern = CUSTOM_ANNOTATIONS[key].header_regex
        return [
            data_types.AnnotationInfo(
                f"{key}{SUB_ANNOTAION_DELIMITER}{sub_key}",
                number,
                val_type,
                description,
                subindex=i,
            )
            for i, sub_key in enumerate(re.findall(pattern, description))
        ]

    return [data_types.AnnotationInfo(key, number, val_type, description)]


def _safe_header_get(header, key: str, default):
    try:
        return header[key]
    except Exception:
        return default


def create_annotation_meta_map(
    annotation_infos: data_types.AnnotationInfoList,
) -> dict[str, data_types.AnnotationInfo]:
    return {
        k: data_types.AnnotationInfo(
            k,
            annotation_infos.number[i],
            annotation_infos.val_type[i],
            annotation_infos.description[i],
            subindex=annotation_infos.subindex[i],
        )
        for i, k in enumerate(annotation_infos.key)
    }


def create_sub_annotation_meta_map(
    annotation_infos: data_types.AnnotationInfoList,
) -> dict[tuple[str, int], data_types.AnnotationInfo]:
    sub_meta_map = {}
    for i, subindex in enumerate(annotation_infos.subindex):
        if not isinstance(subindex, int):
            continue
        key = (annotation_infos.key[i].split(SUB_ANNOTAION_DELIMITER)[0], subindex)
        ann_info = data_types.AnnotationInfo(
            annotation_infos.key[i],
            annotation_infos.number[i],
            annotation_infos.val_type[i],
            annotation_infos.description[i],
            subindex=subindex,
        )
        sub_meta_map[key] = ann_info
    return sub_meta_map
