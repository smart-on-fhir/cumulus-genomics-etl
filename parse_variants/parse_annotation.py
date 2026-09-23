import logging
import urllib.parse

import cyvcf2

from shared import data_types, parse_annotation_headers

logger = logging.getLogger()
logger.setLevel("INFO")

default = data_types.AnnotationInfo("my_default_vcf", "0", "__", "1", "String")


def process_annotations(
    variant: cyvcf2.Variant,
    vrs_id: str,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    annotations_to_return: list[str],
) -> dict[str, None | data_types.Annotation]:
    to_return: dict[str, None | data_types.Annotation] = {}
    for ann in variant.INFO:
        extract_annotations(
            vrs_id, ann, meta, sub_meta, batch, annotations_to_return, to_return
        )
    return to_return


def extract_annotations(
    vrs_id: str,
    ann: tuple,
    ann_meta: dict[str, data_types.AnnotationInfo],
    sub_meta: dict[tuple[str, int], data_types.AnnotationInfo],
    batch: data_types.Batch,
    annotations_to_return: list[str],
    to_return: dict[str, None | data_types.Annotation],
) -> None:
    # Some annotations are declared as a string when they're actually a series of values
    # Since this isn't part of the VCF standard, nor any of the defacto extensions
    # We need to deal with this on a case-by-case basis
    #
    # For each of these annotations, we specify:
    # - a regex to parse the INFO header
    # - a delimiter to parse the annotations
    # - the annotation key
    misaligned = False
    if ann[0] in parse_annotation_headers.CUSTOM_ANNOTATIONS:
        ann_header = parse_annotation_headers.CUSTOM_ANNOTATIONS[ann[0]]
        cells = ann[1].split(ann_header.delimiter)
        for index, subval in enumerate(cells):
            # People seem to use uri encoding to avoid having reserved characters in their annotation
            # That's great, but it also makes them unreadable.
            # I undo the encoding. Note- it's important to do this after splitting, not before
            # To avoid adding extra delimiter characters to the annotation row
            subval = urllib.parse.unquote(subval)
            sub_ann_meta = sub_meta.get((ann[0], index), default)
            key = sub_ann_meta.key
            # This _does_ happen. I have no way of enforcing these virtual column misalignments
            # So the best I can do is just fabricate a key and report it
            if sub_ann_meta.key == default.key and not misaligned:
                logger.debug(
                    f"Misaligned sub delimited annotation for VRS ID {vrs_id} ann {ann[0]}"
                )
            else:
                val_arr_str, val_arr_num = _parse_value(
                    subval, sub_ann_meta.val_type, sub_ann_meta.number
                )
            row = (vrs_id, key, val_arr_str, val_arr_num, val_arr_str, val_arr_num)
            batch.annotations.add_row(row)
            if key in annotations_to_return:
                to_return[key] = data_types.Annotation(*row)
    else:
        info = ann_meta.get(ann[0], default)
        val_arr_str, val_arr_num = _parse_value(
            ann[1],
            info.val_type,
            info.number,
        )
        row = (vrs_id, ann[0], val_arr_str, val_arr_num)
        batch.annotations.add_row(row)
        if ann[0] in annotations_to_return:
            to_return[ann[0]] = data_types.Annotation(*row)


def _safe_cast_float(val) -> float | None:
    # The VCF standard doesn't stop people from labeling an annotation as an int, and then
    # supplying a string instead. We drop these values
    try:
        return float(val)
    except Exception:
        logger.warning(f"Failed to parse {val} to float.")
        return None


def _parse_value(value, val_type: str, number: str) -> tuple[list[str], list[float]]:
    # Annotations can be a string, int, or float. They can also be an array of either of those types
    # I have to break most of that out into separate values to make the schema play nicely with parquets
    val_arr_str: list[str] = []
    val_arr_num: list[float] = []
    unknown_type = val_type is None or number is None
    numeric = val_type == "Integer" or val_type == "Float" or val_type == "Flag"
    if unknown_type:
        val_arr_str = value
    elif number == "1" or number == "0":  # single value
        val_arr_str = [] if numeric else [value]
        val_arr_num = [_safe_cast_float(value)] if numeric else []
    else:  # array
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

    return val_arr_str, val_arr_num
