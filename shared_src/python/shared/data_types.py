import dataclasses
import datetime
import logging

import pyarrow as pa
import pydantic

from shared import constants

logger = logging.getLogger()
logger.setLevel("INFO")


def _list(value_type: pa.DataType, nullable_values: bool = False) -> pa.ListType:
    return pa.list_(pa.field("element", value_type, nullable=nullable_values))


# Delta Lake only supports identity (Hive-style) partitions. The bucket partitions
# from the old Iceberg specs have no Delta equivalent, so only identity columns remain.

sample_alias = pa.schema(
    [
        pa.field("sample_id", pa.string(), nullable=False),
        pa.field("alias", pa.string(), nullable=False),
    ]
)

mrn_alias = pa.schema(
    [
        pa.field("mrn", pa.string(), nullable=False),
        pa.field("alias", pa.string(), nullable=False),
    ]
)

annotation_info = pa.schema(
    [
        pa.field("key", pa.string(), nullable=False),
        pa.field("number", pa.string(), nullable=False),
        pa.field("number_long", pa.string(), nullable=False),
        pa.field("val_type", pa.string(), nullable=False),
        pa.field("description", pa.string(), nullable=False),
    ]
)
annotation_info_partitions = ["key"]

parsed_variant = pa.schema(
    [
        pa.field("chrom", pa.string(), nullable=False),
        pa.field("start", pa.int32(), nullable=False),
        pa.field("ref", pa.string(), nullable=False),
        pa.field("alleles", _list(pa.string()), nullable=False),
        pa.field("vrs_id", pa.string(), nullable=False),
        pa.field("gene", pa.string(), nullable=False),
    ]
)
parsed_variant_partitions = ["chrom"]

sample_variant = pa.schema(
    [
        pa.field("vrs_id", pa.string(), nullable=False),
        pa.field("genotype", pa.string(), nullable=False),
        pa.field("sample_ids", _list(pa.int32()), nullable=False),
        pa.field(constants.SHARED_COLUMNS_VCF_ID, pa.string(), nullable=False),
    ]
)
sample_variant_partitions = [constants.SHARED_COLUMNS_VCF_ID, "genotype"]

annotation = pa.schema(
    [
        pa.field("vrs_id", pa.string(), nullable=False),
        pa.field("key", pa.string(), nullable=False),
        pa.field(
            "val_arr_str", _list(pa.string(), nullable_values=True), nullable=False
        ),
        pa.field(
            "val_arr_num", _list(pa.float32(), nullable_values=True), nullable=False
        ),
    ]
)

vcf = pa.schema(
    [
        pa.field("file_name", pa.string(), nullable=False),
        pa.field("date_parsed", pa.date32(), nullable=True),
        pa.field("build", pa.string(), nullable=True),
        pa.field("sample_ids", _list(pa.string()), nullable=False),
    ]
)
vcf_partitions = ["file_name"]

sample = pa.schema(
    [
        pa.field("resourceType", pa.string(), nullable=False),
        pa.field("status", pa.string(), nullable=True),
        pa.field("receivedTime", pa.string(), nullable=True),
        pa.field("note", pa.string(), nullable=True),
        pa.field(
            "subject",
            pa.struct(
                [
                    pa.field("id", pa.string(), nullable=True),
                    pa.field("display", pa.string(), nullable=True),
                    pa.field("type", pa.string(), nullable=True),
                    pa.field("reference", pa.string(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        pa.field(
            "identifier",
            _list(
                pa.struct(
                    [
                        pa.field("system", pa.string(), nullable=False),
                        pa.field("value", pa.string(), nullable=True),
                    ]
                ),
                nullable_values=True,
            ),
            nullable=True,
        ),
        pa.field("_batch_number", pa.int32(), nullable=False),
        pa.field("_vcf_id", pa.string(), nullable=False),
    ]
)
sample_partitions = ["_vcf_id"]


class SchemaBackedDataDict:
    data: list[dict]

    def table_name(self) -> str:
        raise NotImplementedError("Must implement table_name method")

    def schema(self) -> pa.Schema:
        raise NotImplementedError("Must implement schema method")

    def partition_by(self) -> list[str]:
        return []

    def clear_table_fields(self) -> str | None:
        return constants.SHARED_COLUMNS_VCF_ID

    def __len__(self) -> int:
        return len(self.data)


class SampleList(SchemaBackedDataDict):
    def __init__(self, data: list[dict]):
        self.data = data

    def table_name(self) -> str:
        return f"{constants.GENOMICS_DB_PREFIX}sample"

    def schema(self) -> pa.Schema:
        return sample

    def partition_by(self) -> list[str]:
        return sample_partitions

    def clear_table_fields(self) -> str:
        return "_vcf_id"

    def merge_keys(self) -> list[str]:
        return []


class SchemaBackedDataObject:
    def table_name(self) -> str:
        raise NotImplementedError("Must implement table_name method")

    def schema(self) -> pa.Schema:
        raise NotImplementedError("Must implement schema method")

    def partition_by(self) -> list[str]:
        return []

    def clear_table_fields(self) -> str | None:
        return constants.SHARED_COLUMNS_VCF_ID

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        raise NotImplementedError("Must implement to_tuple method")

    def add_row(self, row: tuple):
        raise NotImplementedError("Must implement add_row method")

    def __len__(self) -> int:
        raise NotImplementedError("Must implement __len__ method")


type PADataType = SchemaBackedDataObject | SchemaBackedDataDict


class SampleAliasList(SchemaBackedDataObject):
    def __init__(self):
        self.sample_id: list[str] = []
        self.alias: list[str] = []

    def table_name(self) -> str:
        return f"{constants.GENOMICS_DB_PREFIX}sample_alias"

    def schema(self) -> pa.Schema:
        return sample_alias

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (self.sample_id, self.alias)

    def add_row(self, row: tuple):
        self.sample_id.append(row[0])
        self.alias.append(row[1])

    def merge_keys(self) -> list[str]:
        return []

    def __len__(self) -> int:
        return len(self.sample_id)


class MrnAliasList(SchemaBackedDataObject):
    def __init__(self):
        self.mrn: list[str] = []
        self.alias: list[str] = []

    def table_name(self) -> str:
        return f"{constants.GENOMICS_DB_PREFIX}mrn_alias"

    def schema(self) -> pa.Schema:
        return mrn_alias

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (self.mrn, self.alias)

    def add_row(self, row: tuple):
        self.mrn.append(row[0])
        self.alias.append(row[1])

    def merge_keys(self) -> list[str]:
        return []

    def __len__(self) -> int:
        return len(self.mrn)


@dataclasses.dataclass
class AnnotationInfo:
    key: str
    number: str
    val_type: str
    description: str
    number_long: str = "0"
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
        return f"{constants.GENOMICS_DB_PREFIX}annotation_info"

    def schema(self) -> pa.Schema:
        return annotation_info

    def partition_by(self) -> list[str]:
        return annotation_info_partitions

    def clear_table_fields(self) -> None:
        # Shared across VCFs, so there is no per-VCF column to clear by
        return None

    def merge_keys(self) -> list[str]:
        return ["key"]

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.key,
            self.number,
            self.number_long,
            self.val_type,
            self.description,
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
        return f"{constants.GENOMICS_DB_PREFIX}variant"

    def schema(self) -> pa.Schema:
        return parsed_variant

    def partition_by(self) -> list[str]:
        return parsed_variant_partitions

    def merge_keys(self) -> list[str]:
        return ["vrs_id"]

    def clear_table_fields(self) -> None:
        # Shared across VCFs, so there is no per-VCF column to clear by
        return None

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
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
        self.genotype: list[str] = []
        self.sample_ids: list[list[int]] = []

    def table_name(self) -> str:
        return f"{constants.GENOMICS_DB_PREFIX}sample_variant"

    def schema(self) -> pa.Schema:
        return sample_variant

    def partition_by(self) -> list[str]:
        return sample_variant_partitions

    def merge_keys(self) -> list[str]:
        return ["vrs_id", "genotype", constants.SHARED_COLUMNS_VCF_ID]

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.vrs_ids,
            self.genotype,
            self.sample_ids,
            [vcf for _ in range(len(self.vrs_ids))],
        )

    def add_row(self, row: tuple):
        self.vrs_ids.append(row[0])
        self.genotype.append(row[1])
        self.sample_ids.append(row[2])

    def __len__(self) -> int:
        return len(self.vrs_ids)


@dataclasses.dataclass
class Annotation:
    vrs_id: str
    key: str
    val_arr_str: list[str]
    val_arr_num: list[float]


class AnnotationList(SchemaBackedDataObject):
    def __init__(self):
        self.vrs_ids: list[str] = []
        self.keys: list[str] = []
        self.val_arr_strs: list[list[str]] = []
        self.val_arr_nums: list[list[float]] = []

    def table_name(self) -> str:
        return f"{constants.GENOMICS_DB_PREFIX}annotation"

    def schema(self) -> pa.Schema:
        return annotation

    def clear_table_fields(self) -> None:
        # Shared across VCFs, so there is no per-VCF column to clear by
        return None

    def merge_keys(self) -> list[str]:
        return ["vrs_id", "key"]

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.vrs_ids,
            self.keys,
            self.val_arr_strs,
            self.val_arr_nums,
        )

    def add_row(self, row: tuple):
        self.vrs_ids.append(row[0])
        self.keys.append(row[1])
        self.val_arr_strs.append(row[2])
        self.val_arr_nums.append(row[3])

    def add_annotation(self, row: Annotation):
        self.vrs_ids.append(row.vrs_id)
        self.keys.append(row.key)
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
        return f"{constants.GENOMICS_DB_PREFIX}vcf"

    def schema(self) -> pa.Schema:
        return vcf

    def partition_by(self) -> list[str]:
        return vcf_partitions

    def clear_table_fields(self) -> str:
        return "file_name"

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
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

    def merge_keys(self) -> list[str]:
        return []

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


class TableDNE(Exception):
    pass


def from_table_name(table_name: str) -> PADataType:
    match table_name:
        case "vcf":
            return VCFList([], [], [], [])
        case "annotation":
            return AnnotationList()
        case "sample_variant":
            return SampleVariantList()
        case "variant":
            return ParsedVariantList()
        case "annotation_info":
            return AnnotationInfoList()
        case "sample":
            return SampleList([])
        case _:
            raise TableDNE(table_name)


class SampleIndexPair(pydantic.BaseModel):
    sample_id: str
    sample_index: int


class SampleBatch(pydantic.BaseModel):
    build: str
    vcf: str
    batch_num: int
    sample_ids: list[SampleIndexPair]
