import logging

import cyvcf2

from shared import data_types

logger = logging.getLogger()
logger.setLevel("INFO")

default = data_types.AnnotationInfo("__", "1", "String", "")


def get_vrs_id(variant: cyvcf2.Variant, key: str) -> str:
    vrs_id = variant.INFO.get(key)
    if vrs_id is None:
        logger.warning(f"VRS ID not found for variant {variant.CHROM}:{variant.POS}")
        return "NOT FOUND"
    return vrs_id


def process_annotations(
    variant: cyvcf2.Variant,
    vrs_id: str,
    batch: data_types.Batch,
    meta: dict[str, data_types.AnnotationInfo],
) -> None:
    for ann in variant.INFO:
        val_str, val_num, val_arr_str, val_arr_num = _parse_value(
            ann[1], meta.get(ann[0], default).val_type, meta.get(ann[0], default).number
        )
        batch.annotations.add_row(
            (vrs_id, ann[0], val_str, val_num, val_arr_str, val_arr_num)
        )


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


# This is inefficient, but this table is tiny, and this makes access
# a lot easier
def annotation_info_to_arrays(infos: list[data_types.AnnotationInfo]) -> tuple:
    key = []
    number = []
    number_long = []
    val_type = []
    description = []
    for info in infos:
        key.append(info.key)
        number.append(info.number)
        number_long.append(info.number_long)
        val_type.append(info.val_type)
        description.append(info.description)
    return key, number, number_long, val_type, description
