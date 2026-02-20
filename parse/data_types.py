import datetime
import logging

import pyarrow as pa
from typing_extensions import TypeAlias

logger = logging.getLogger()
logger.setLevel("INFO")


class AnnotationInfo:
    def __init__(self, key: str, number: str, val_type: str, description: str):
        self.key = key
        self.number = number
        self.number_long = self._explain_number(number, key)
        self.val_type = val_type
        self.description = description

    def __eq__(self, other):
        return (
            self.key == other.key
            and self.number == other.number
            and self.number_long == other.number_long
            and self.val_type == other.val_type
            and self.description == other.description
        )

    def table_name(self) -> str:
        return "annotation_info"

    def _explain_number(self, number: str, key: str) -> str:
        if number == "0":
            return "Flag"
        if number == "1":
            return "Single value"
        if number == "A":
            return "Value per alternate allele"
        if number == "R":
            return "Value per allele, including reference"
        if number == "G":
            return "Value per genotype (0/0, 0/1, 1/1 ...)"
        if number == ".":
            return "Variable number of values"
        logger.warning(f"Unable to parse number for INFO ID {key}")
        return "Unknown"


annotation_info = pa.schema(
    [
        ("key", pa.string()),
        ("number", pa.string()),
        ("number_long", pa.string()),
        ("val_type", pa.string()),
        ("description", pa.string()),
    ]
)

parsed_variant = pa.schema(
    [
        ("chrom", pa.string()),
        ("start", pa.int64()),
        ("ref", pa.string()),
        ("alleles", pa.list_(pa.string())),
        ("locus", pa.string()),
    ]
)
ParsedVariantList: TypeAlias = tuple[
    list[str],  # chrom
    list[int],  # start
    list[str],  # ref
    list[list[str]],  # alleles
    list[str],  # locus
]
ParsedVariant: TypeAlias = tuple[str, int, str, list[str], str]

sample_variant = pa.schema(
    [
        ("locus", pa.string()),
        ("allele_1", pa.int64()),
        ("allele_2", pa.int64()),
        ("sample_id", pa.string()),
    ]
)

SampleVariantList: TypeAlias = tuple[
    list[str],  # locus
    list[int],  # allele_1
    list[int],  # allele_2
    list[str],  # sample_id
]
SampleVariant: TypeAlias = tuple[str, int, int, str]

annotation = pa.schema(
    [
        ("locus", pa.string()),
        ("key", pa.string()),
        ("val_str", pa.string()),
        ("val_num", pa.float64()),
        ("val_arr_str", pa.list_(pa.string())),
        ("val_arr_num", pa.list_(pa.float64())),
    ]
)

AnnotationList: TypeAlias = tuple[
    list[str],  # locus
    list[str],  # key
    list[str | None],  # val_str
    list[float | None],  # val_num
    list[list[str]],  # val_arr_str
    list[list[float]],  # val_arr_num
]
Annotation: TypeAlias = tuple[
    str, str, str | None, float | None, list[str], list[float]
]

vcf = pa.schema(
    [
        ("file_name", pa.string()),
        ("date_parsed", pa.date64()),
        ("build", pa.string()),
        ("sample_ids", pa.list_(pa.string())),
    ]
)
VCFSchemaList: TypeAlias = tuple[
    list[str],
    list[datetime.datetime],
    list[str],
    list[list[str]],
]

Batch: TypeAlias = tuple[ParsedVariantList, SampleVariantList, AnnotationList]


def add_sv_to_batch(batch: Batch, to_add: SampleVariantList):
    svl: SampleVariantList = batch[1]
    for i, val in enumerate(to_add):
        svl[i].extend(val)


def add_pv_to_batch(batch: Batch, to_add: ParsedVariant):
    pvl: ParsedVariantList = batch[0]
    for i, val in enumerate(to_add):
        pvl[i].append(val)


def add_ann_to_batch(batch: Batch, to_add: AnnotationList):
    ann_list: AnnotationList = batch[2]
    for i, val in enumerate(to_add):
        ann_list[i].extend(val)


def e_sample_variant_list() -> SampleVariantList:
    return [], [], [], []


def e_parsed_variant_list() -> ParsedVariantList:
    return [], [], [], [], []


def e_annotation_list() -> AnnotationList:
    return [], [], [], [], [], []
