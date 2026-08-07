import logging
import urllib.parse

import cyvcf2

from shared import data_types, parse_annotation_headers

logger = logging.getLogger()
logger.setLevel("INFO")

default = data_types.AnnotationInfo("my_default_vcf", "range", "__", "1", "String", "")


def get_vrs_id(variant: cyvcf2.Variant, key: str) -> str:
    vrs_id = variant.INFO.get(key)
    if vrs_id is None:
        logger.warning(f"VRS ID not found for variant {variant.CHROM}:{variant.POS}")
        return "NOT FOUND"
    return urllib.parse.unquote(vrs_id)


def get_gene(variant: cyvcf2.Variant, key: str) -> str:
    gene = variant.INFO.get(key)
    if gene is None:
        logger.warning(f"Gene not found for variant {variant.CHROM}:{variant.POS}")
        return "UNKNOWN"
    return gene


def process_annotations(
    variant: cyvcf2.Variant,
    vrs_id: str,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    # some annotations are relevant to other parts of the ETL, namely VRS ID and gene
    # we return those
    annotations_to_return: list[str],
) -> tuple[None | data_types.Annotation, ...]:
    to_return: list[None | data_types.Annotation] = [None] * len(annotations_to_return)
    for ann in variant.INFO:
        annotations = extract_annotations(vrs_id, ann, meta, sub_meta)
        for a in annotations:
            batch.annotations.add_annotation(a)
            if a.key in annotations_to_return:
                to_return[annotations_to_return.index(a.key)] = a
    return tuple(to_return)


def extract_annotations(
    vrs_id: str,
    ann: tuple,
    ann_meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
) -> list[data_types.Annotation]:
    # Some annotations are declared as a string when they're actually a series of values
    # Since this isn't part of the VCF standard, nor any of the defacto extensions
    # We need to deal with this on a case-by-case basis
    #
    # For each of these annotations, we specify:
    # - a regex to parse the INFO header
    # - a delimiter to parse the annotations
    # - the annotation key
    rows = []
    misaligned = False
    if ann[0] in parse_annotation_headers.CUSTOM_ANNOTATIONS:
        ann_header = parse_annotation_headers.CUSTOM_ANNOTATIONS[ann[0]]
        repaired_str = urllib.parse.unquote(ann[1])
        for index, subval in enumerate(repaired_str.split(ann_header.delimiter)):
            sub_ann_meta = sub_meta.get((ann[0], index), default)
            key = sub_ann_meta.key
            # This _does_ happen. I have no way of enforcing these virtual column misalignments
            # So the best I can do is just fabricate a key and report it
            if sub_ann_meta.key == default.key and not misaligned:
                logger.debug(
                    f"Misaligned sub delimited annotation for VRS ID {vrs_id} ann {ann[0]}"
                )
                misaligned = True
                key = f"{ann[0]}__{index}"
                val_str, val_num, val_arr_str, val_arr_num = (None, None, [], [])
            else:
                val_str, val_num, val_arr_str, val_arr_num = _parse_value(
                    subval, sub_ann_meta.val_type, sub_ann_meta.number
                )
            parsed = data_types.Annotation(
                vrs_id, key, val_str, val_num, val_arr_str, val_arr_num
            )
            rows.append(parsed)
    else:
        val_str, val_num, val_arr_str, val_arr_num = _parse_value(
            ann[1],
            ann_meta.get(ann[0], default).val_type,
            ann_meta.get(ann[0], default).number,
        )
        parsed = data_types.Annotation(
            vrs_id, ann[0], val_str, val_num, val_arr_str, val_arr_num
        )
        rows.append(parsed)
    return rows


def _safe_cast_float(val) -> float | None:
    # The VCF standard doesn't stop people from labeling an annotation as an int, and then
    # supplying a string instead. We drop these values
    try:
        return float(val)
    except Exception:
        logger.warning(f"Failed to parse {val} to float.")
        return None


def _parse_value(
    value, val_type: str, number: str
) -> tuple[str | None, float | None, list[str], list[float]]:
    # Annotations can be a string, int, or float. They can also be an array of either of those types
    # I have to break most of that out into separate values to make the schema play nicely with parquets
    val_str: str | None = None
    val_num: float | None = None
    val_arr_str: list[str] | None = []
    val_arr_num: list[float] | None = []
    unknown_type = val_type is None or number is None
    numeric = val_type == "Integer" or val_type == "Float" or val_type == "Flag"
    if unknown_type:
        val_str = value
    elif number == "1" or number == "0":  # single value
        val_str = None if numeric else value
        val_num = _safe_cast_float(value) if numeric else None
    else:  # array
        # if the row has a single allele, there may be a single value that still belongs to
        # an annotation with an array type. In this case, we want the value to be a single element
        # array so that it places nicely with other values
        value = (
            value
            if (hasattr(value, "__iter__") and type(value) is not str)
            else [value]
        )
        val_arr_str = [] if numeric else value
        val_arr_num = (
            [x for v in value if (x := _safe_cast_float(v)) is not None]
            if numeric
            else []
        )

    return val_str, val_num, val_arr_str, val_arr_num
