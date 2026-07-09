import datetime
import logging
from dataclasses import dataclass

import pyarrow as pa

logger = logging.getLogger()
logger.setLevel("INFO")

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
        ("vrs_id", pa.string()),
        ("gene", pa.string()),
    ]
)

sample_variant = pa.schema(
    [
        ("vrs_id", pa.string()),
        ("allele_1", pa.int64()),
        ("allele_2", pa.int64()),
        ("sample_id", pa.string()),
    ]
)

annotation = pa.schema(
    [
        ("vrs_id", pa.string()),
        ("key", pa.string()),
        ("val_str", pa.string()),
        ("val_num", pa.float64()),
        ("val_arr_str", pa.list_(pa.string())),
        ("val_arr_num", pa.list_(pa.float64())),
    ]
)

vcf = pa.schema(
    [
        ("file_name", pa.string()),
        ("date_parsed", pa.date64()),
        ("build", pa.string()),
        ("sample_ids", pa.list_(pa.string())),
    ]
)


class SchemaBackedDataObject:
    def table_name(self) -> str:
        raise NotImplementedError("Must implement table_name method")

    def schema(self) -> pa.Schema:
        raise NotImplementedError("Must implement schema method")

    def to_tuple(self) -> tuple:
        raise NotImplementedError("Must implement to_tuple method")

    def add_row(self, row):
        raise NotImplementedError("Must implement add_row method")

    def __len__(self) -> int:
        raise NotImplementedError("Must implement __len__ method")


@dataclass
class AnnotationInfo:
    key: str
    number: str
    val_type: str
    description: str
    number_long: str = ""
    subindex: int | None = None

    def __post_init__(self):
        self.number_long = self._explain_number()

    def _explain_number(self) -> str:
        if self.number == "0":
            return "Flag"
        if self.number == "1":
            return "Single value"
        if self.number == "A":
            return "Value per alternate allele"
        if self.number == "R":
            return "Value per allele, including reference"
        if self.number == "G":
            return "Value per genotype (0/0, 0/1, 1/1 ...)"
        if self.number == ".":
            return "Variable number of values"
        logger.warning(f"Unable to parse number for INFO ID {self.key}")
        return "Unknown"


class AnnotationInfoList(SchemaBackedDataObject):
    def __init__(self):
        self.key: list[str] = []
        self.number: list[str] = []
        self.number_long: list[str] = []
        self.val_type: list[str] = []
        self.description: list[str] = []
        self.subindex: list[int | None] = []

    def table_name(self) -> str:
        return "annotation_info"

    def schema(self) -> pa.Schema:
        return annotation_info

    def to_tuple(self) -> tuple:
        return (
            self.key,
            self.number,
            self.number_long,
            self.val_type,
            self.description,
            self.subindex,
        )

    def add_row(self, row: tuple):
        self.key.append(row[0])
        self.number.append(row[1])
        self.number_long.append(row[2])
        self.val_type.append(row[3])
        self.description.append(row[4])
        self.subindex.append(row[5])

    def add_annotations(self, rows: list[AnnotationInfo]):
        for row in rows:
            self.key.append(row.key)
            self.number.append(row.number)
            self.number_long.append(row.number_long)
            self.val_type.append(row.val_type)
            self.description.append(row.description)
            self.subindex.append(row.subindex)

    def __len__(self) -> int:
        return len(self.key)


class ParsedVariantList(SchemaBackedDataObject):
    def __init__(self):
        self.chrom: list[str] = []
        self.start: list[int] = []
        self.ref: list[str] = []
        self.alleles: list[list[str]] = []
        self.vrs_id: list[str] = []
        self.gene: list[str] = []

    def table_name(self) -> str:
        return "variant"

    def schema(self) -> pa.Schema:
        return parsed_variant

    def to_tuple(self) -> tuple:
        return (
            self.chrom,
            self.start,
            self.ref,
            self.alleles,
            self.vrs_id,
            self.gene,
        )

    def add_row(self, row: tuple):
        self.chrom.append(row[0])
        self.start.append(row[1])
        self.ref.append(row[2])
        self.alleles.append(row[3])
        self.vrs_id.append(row[4])
        self.gene.append(row[5])

    def __len__(self) -> int:
        return len(self.chrom)


class SampleVariantList(SchemaBackedDataObject):
    def __init__(self):
        self.vrs_ids: list[str] = []
        self.allele_1: list[int] = []
        self.allele_2: list[int] = []
        self.sample_ids: list[str] = []

    def table_name(self) -> str:
        return "sample_variant"

    def schema(self) -> pa.Schema:
        return sample_variant

    def to_tuple(self) -> tuple:
        return (
            self.vrs_ids,
            self.allele_1,
            self.allele_2,
            self.sample_ids,
        )

    def add_row(self, row: tuple):
        self.vrs_ids.append(row[0])
        self.allele_1.append(row[1])
        self.allele_2.append(row[2])
        self.sample_ids.append(row[3])

    def __len__(self) -> int:
        return len(self.vrs_ids)


@dataclass
class Annotation:
    vrs_id: str
    key: str
    val_str: str | None
    val_num: float | None
    val_arr_str: list[str]
    val_arr_num: list[float]


class AnnotationList(SchemaBackedDataObject):
    def __init__(self):
        self.vrs_ids: list[str] = []
        self.keys: list[str] = []
        self.val_strs: list[str | None] = []
        self.val_nums: list[float | None] = []
        self.val_arr_strs: list[list[str]] = []
        self.val_arr_nums: list[list[float]] = []

    def table_name(self) -> str:
        return "annotation"

    def schema(self) -> pa.Schema:
        return annotation

    def to_tuple(self) -> tuple:
        return (
            self.vrs_ids,
            self.keys,
            self.val_strs,
            self.val_nums,
            self.val_arr_strs,
            self.val_arr_nums,
        )

    def add_row(self, row: tuple):
        self.vrs_ids.append(row[0])
        self.keys.append(row[1])
        self.val_strs.append(row[2])
        self.val_nums.append(row[3])
        self.val_arr_strs.append(row[4])
        self.val_arr_nums.append(row[5])

    def add_annotation(self, row: Annotation):
        self.vrs_ids.append(row.vrs_id)
        self.keys.append(row.key)
        self.val_strs.append(row.val_str)
        self.val_nums.append(row.val_num)
        self.val_arr_strs.append(row.val_arr_str)
        self.val_arr_nums.append(row.val_arr_num)

    def __len__(self) -> int:
        return len(self.vrs_ids)


class VCFList(SchemaBackedDataObject):
    def __init__(
        self,
        file_names: list[str],
        date_parsed: list[datetime.datetime],
        builds: list[str],
        sample_ids: list[list[str]],
    ):
        self.file_names: list[str] = file_names
        self.date_parsed: list[datetime.datetime] = date_parsed
        self.builds: list[str] = builds
        self.sample_ids: list[list[str]] = sample_ids

    def table_name(self) -> str:
        return "vcf"

    def schema(self) -> pa.Schema:
        return vcf

    def to_tuple(self) -> tuple:
        return (
            self.file_names,
            self.date_parsed,
            self.builds,
            self.sample_ids,
        )

    def add_row(self, row: tuple):
        self.file_names.append(row[0])
        self.date_parsed.append(row[1])
        self.builds.append(row[2])
        self.sample_ids.append(row[3])

    def __len__(self) -> int:
        return len(self.file_names)


class Batch:
    def __init__(self):
        self.parsed_variants = ParsedVariantList()
        self.sample_variants = SampleVariantList()
        self.annotations = AnnotationList()


class SampleShell:
    def __init__(self, sample_id: str, build: str, vcf: str):
        self.sample_id = sample_id
        self.build = build
        self.vcf = vcf

    def __eq__(self, other):
        return (
            self.sample_id == other.sample_id
            and self.build == other.build
            and self.vcf == other.vcf
        )
