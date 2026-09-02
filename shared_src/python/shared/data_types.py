import dataclasses
import datetime
import logging

from pyiceberg import partitioning, schema, transforms, types

from shared import constants

logger = logging.getLogger()
logger.setLevel("INFO")

sample_alias = schema.Schema(
    types.NestedField(
        name="sample_id", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="alias", field_id=2, field_type=types.StringType(), required=True
    ),
)
sample_alias_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=1,
        field_id=1000,
        transform=transforms.BucketTransform(100),
        name="sample_id_100",
    ),
    partitioning.PartitionField(
        source_id=2,
        field_id=1000,
        transform=transforms.BucketTransform(100),
        name="alias_100",
    ),
)
mrn_alias = schema.Schema(
    types.NestedField(
        name="mrn", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="alias", field_id=2, field_type=types.StringType(), required=True
    ),
)
mrn_alias_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=1,
        field_id=1000,
        transform=transforms.BucketTransform(100),
        name="mrn_100",
    ),
    partitioning.PartitionField(
        source_id=2,
        field_id=1000,
        transform=transforms.BucketTransform(100),
        name="alias_100",
    ),
)


annotation_info = schema.Schema(
    types.NestedField(
        name="key", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="number", field_id=2, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="number_long", field_id=3, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="val_type", field_id=4, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="description", field_id=5, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_RUN_ID,
        field_id=6,
        field_type=types.StringType(),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_CHUNK_ID,
        field_id=7,
        field_type=types.StringType(),
        required=True,
    ),
)

annotation_info_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=6,
        field_id=1000,
        transform=transforms.IdentityTransform(),
        name=constants.SHARED_COLUMNS_RUN_ID,
    ),
    partitioning.PartitionField(
        source_id=1, field_id=1002, transform=transforms.IdentityTransform(), name="key"
    ),
)

parsed_variant = schema.Schema(
    types.NestedField(
        name="chrom", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="start", field_id=2, field_type=types.IntegerType(), required=True
    ),
    types.NestedField(
        name="ref", field_id=3, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="alleles",
        field_id=4,
        field_type=types.ListType(element_id=5, element_type=types.StringType()),
        required=True,
    ),
    types.NestedField(
        name="vrs_id", field_id=6, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="gene", field_id=7, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_RUN_ID,
        field_id=8,
        field_type=types.StringType(),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_CHUNK_ID,
        field_id=9,
        field_type=types.StringType(),
        required=True,
    ),
)

parsed_variant_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=1,
        field_id=1000,
        transform=transforms.IdentityTransform(),
        name="chrom",
    ),
    partitioning.PartitionField(
        source_id=6,
        field_id=1002,
        transform=transforms.BucketTransform(16),
        name="vrs_id_16",
    ),
    partitioning.PartitionField(
        source_id=7,
        field_id=1003,
        transform=transforms.BucketTransform(8),
        name="gene_8",
    ),
)

sample_variant = schema.Schema(
    types.NestedField(
        name="vrs_id", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="allele_1", field_id=2, field_type=types.IntegerType(), required=True
    ),
    types.NestedField(
        name="allele_2", field_id=3, field_type=types.IntegerType(), required=True
    ),
    types.NestedField(
        name="sample_id", field_id=4, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_RUN_ID,
        field_id=5,
        field_type=types.StringType(),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_CHUNK_ID,
        field_id=6,
        field_type=types.StringType(),
        required=True,
    ),
)

sample_variant_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=5,
        field_id=1000,
        transform=transforms.IdentityTransform(),
        name=constants.SHARED_COLUMNS_RUN_ID,
    ),
    partitioning.PartitionField(
        source_id=1,
        field_id=1002,
        transform=transforms.BucketTransform(16),
        name="vrs_id_16",
    ),
    partitioning.PartitionField(
        source_id=4,
        field_id=1003,
        transform=transforms.BucketTransform(8),
        name="sample_id_8",
    ),
)

annotation = schema.Schema(
    types.NestedField(
        name="vrs_id", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="key", field_id=2, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="val_str",
        field_id=3,
        field_type=types.StringType(),
        required=False,
        nullable=True,
    ),
    types.NestedField(
        name="val_num",
        field_id=4,
        field_type=types.FloatType(),
        required=False,
        nullable=True,
    ),
    types.NestedField(
        name="val_arr_str",
        field_id=5,
        field_type=types.ListType(
            element_id=6, element_type=types.StringType(), nullable=True
        ),
        required=True,
    ),
    types.NestedField(
        name="val_arr_num",
        field_id=7,
        field_type=types.ListType(
            element_id=8, element_type=types.FloatType(), nullable=True
        ),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_RUN_ID,
        field_id=9,
        field_type=types.StringType(),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_CHUNK_ID,
        field_id=10,
        field_type=types.StringType(),
        required=True,
    ),
)

annotation_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=1,
        field_id=1002,
        transform=transforms.BucketTransform(64),
        name="vrs_id_64",
    ),
    partitioning.PartitionField(
        source_id=2,
        field_id=1003,
        transform=transforms.BucketTransform(64),
        name="key_64",
    ),
)


vcf = schema.Schema(
    types.NestedField(
        name="file_name", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="date_parsed", field_id=2, field_type=types.DateType(), required=False
    ),
    types.NestedField(
        name="build", field_id=3, field_type=types.StringType(), required=False
    ),
    types.NestedField(
        name="sample_ids",
        field_id=4,
        field_type=types.ListType(element_id=5, element_type=types.StringType()),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_RUN_ID,
        field_id=6,
        field_type=types.StringType(),
        required=True,
    ),
    types.NestedField(
        name=constants.SHARED_COLUMNS_CHUNK_ID,
        field_id=7,
        field_type=types.StringType(),
        required=True,
    ),
)

vcf_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=6,
        field_id=1000,
        transform=transforms.IdentityTransform(),
        name=constants.SHARED_COLUMNS_RUN_ID,
    ),
)

sample = schema.Schema(
    types.NestedField(
        name="resourceType", field_id=1, field_type=types.StringType(), required=True
    ),
    types.NestedField(
        name="status", field_id=2, field_type=types.StringType(), required=False
    ),
    types.NestedField(
        name="receivedTime", field_id=3, field_type=types.StringType(), required=False
    ),
    types.NestedField(
        name="note", field_id=4, field_type=types.StringType(), required=False
    ),
    types.NestedField(
        name="subject",
        field_id=5,
        field_type=types.StructType(
            types.NestedField(
                name="id", field_id=6, field_type=types.StringType(), required=False
            ),
            types.NestedField(
                name="display",
                field_id=7,
                field_type=types.StringType(),
                required=False,
            ),
            types.NestedField(
                name="type", field_id=8, field_type=types.StringType(), required=False
            ),
            types.NestedField(
                name="reference",
                field_id=9,
                field_type=types.StringType(),
                required=False,
            ),
        ),
        required=False,
    ),
    types.NestedField(
        name="identifier",
        field_id=10,
        field_type=types.ListType(
            element_id=11,
            element_type=types.StructType(
                types.NestedField(
                    name="system",
                    field_id=12,
                    field_type=types.StringType(),
                    required=True,
                ),
                types.NestedField(
                    name="value",
                    field_id=13,
                    field_type=types.StringType(),
                    required=False,
                ),
            ),
            element_required=False,
        ),
        required=False,
    ),
    types.NestedField(
        name="_batch_number", field_id=14, field_type=types.IntegerType(), required=True
    ),
    types.NestedField(
        name="_run_id", field_id=15, field_type=types.StringType(), required=True
    ),
)

sample_partitions = partitioning.PartitionSpec(
    partitioning.PartitionField(
        source_id=15,
        field_id=1000,
        transform=transforms.IdentityTransform(),
        name="_run_id",
    ),
    partitioning.PartitionField(
        source_id=14,
        field_id=1001,
        transform=transforms.BucketTransform(16),
        name="_batch_number_16",
    ),
)


class SchemaBackedDataDict:
    data: list[dict]

    def table_name(self) -> str:
        raise NotImplementedError("Must implement table_name method")

    def schema(self) -> schema.Schema:
        raise NotImplementedError("Must implement schema method")

    def partition_spec(self) -> partitioning.PartitionSpec:
        raise NotImplementedError("Must implement partition_spec method")

    def clear_table_fields(self) -> str:
        return constants.SHARED_COLUMNS_RUN_ID

    def overwrite_filter_fields(self) -> list[str]:
        return [constants.SHARED_COLUMNS_RUN_ID, constants.SHARED_COLUMNS_CHUNK_ID]

    def __len__(self) -> int:
        return len(self.data)


class SampleList(SchemaBackedDataDict):
    def __init__(self, data: list[dict]):
        self.data = data

    def table_name(self) -> str:
        return "sample"

    def schema(self) -> schema.Schema:
        return sample

    def partition_spec(self) -> partitioning.PartitionSpec:
        return sample_partitions

    def overwrite_filter_fields(self) -> list[str]:
        return ["_run_id", "_batch_number"]

    def clear_table_fields(self) -> str:
        return "_run_id"


class SchemaBackedDataObject:
    def table_name(self) -> str:
        raise NotImplementedError("Must implement table_name method")

    def schema(self) -> schema.Schema:
        raise NotImplementedError("Must implement schema method")

    def partition_spec(self) -> partitioning.PartitionSpec:
        raise NotImplementedError("Must implement partition_spec method")

    def clear_table_fields(self) -> str:
        return constants.SHARED_COLUMNS_RUN_ID

    def overwrite_filter_fields(self) -> list[str]:
        return [constants.SHARED_COLUMNS_RUN_ID, constants.SHARED_COLUMNS_CHUNK_ID]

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
        return "sample_alias"

    def schema(self) -> schema.Schema:
        return sample_alias

    def partition_spec(self) -> partitioning.PartitionSpec:
        return sample_alias_partitions

    def overwrite_filter_fields(self) -> list[str]:
        return []

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (self.sample_id, self.alias)

    def add_row(self, row: tuple):
        self.sample_id.append(row[0])
        self.alias.append(row[1])

    def __len__(self) -> int:
        return len(self.sample_id)


class MrnAliasList(SchemaBackedDataObject):
    def __init__(self):
        self.mrn: list[str] = []
        self.alias: list[str] = []

    def table_name(self) -> str:
        return "mrn_alias"

    def schema(self) -> schema.Schema:
        return mrn_alias

    def partition_spec(self) -> partitioning.PartitionSpec:
        return mrn_alias_partitions

    def overwrite_filter_fields(self) -> list[str]:
        return []

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (self.mrn, self.alias)

    def add_row(self, row: tuple):
        self.mrn.append(row[0])
        self.alias.append(row[1])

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
        return "annotation_info"

    def schema(self) -> schema.Schema:
        return annotation_info

    def partition_spec(self) -> partitioning.PartitionSpec:
        return annotation_info_partitions

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.key,
            self.number,
            self.number_long,
            self.val_type,
            self.description,
            [vcf for _ in range(len(self.key))],
            [range_str for _ in range(len(self.key))],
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

    def schema(self) -> schema.Schema:
        return parsed_variant

    def partition_spec(self) -> partitioning.PartitionSpec:
        return parsed_variant_partitions

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.chrom,
            self.start,
            self.ref,
            self.alleles,
            self.vrs_id,
            self.gene,
            [vcf for _ in range(len(self.chrom))],
            [range_str for _ in range(len(self.chrom))],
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

    def schema(self) -> schema.Schema:
        return sample_variant

    def partition_spec(self) -> partitioning.PartitionSpec:
        return sample_variant_partitions

    def clear_table_fields(self) -> str:
        return "_run_id"

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.vrs_ids,
            self.allele_1,
            self.allele_2,
            self.sample_ids,
            [vcf for _ in range(len(self.vrs_ids))],
            [range_str for _ in range(len(self.vrs_ids))],
        )

    def add_row(self, row: tuple):
        self.vrs_ids.append(row[0])
        self.allele_1.append(row[1])
        self.allele_2.append(row[2])
        self.sample_ids.append(row[3])

    def __len__(self) -> int:
        return len(self.vrs_ids)


@dataclasses.dataclass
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

    def schema(self) -> schema.Schema:
        return annotation

    def partition_spec(self) -> partitioning.PartitionSpec:
        return annotation_partitions

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.vrs_ids,
            self.keys,
            self.val_strs,
            self.val_nums,
            self.val_arr_strs,
            self.val_arr_nums,
            [vcf for _ in range(len(self.vrs_ids))],
            [range_str for _ in range(len(self.vrs_ids))],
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

    def schema(self) -> schema.Schema:
        return vcf

    def partition_spec(self) -> partitioning.PartitionSpec:
        return vcf_partitions

    def to_tuple(self, vcf: str, range_str: str) -> tuple:
        return (
            self.file_names,
            self.date_parsed,
            self.builds,
            self.sample_ids,
            [vcf for _ in range(len(self.file_names))],
            [range_str for _ in range(len(self.file_names))],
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
