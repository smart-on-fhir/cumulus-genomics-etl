import dataclasses
import datetime
import io
import pathlib
import tempfile
from collections import abc

import boto3
import moto
import pyarrow.parquet as pq
import pytest

from shared import constants, data_types, pq_persist


@dataclasses.dataclass
class PQData:
    empty_obj: abc.Callable[[], data_types.PADataType]
    starting_data_t: list[tuple]
    starting_data_d: list[dict]
    expected_data: list[dict]
    vcf_name: str
    batch_id: str


test_data: list[PQData] = [
    PQData(
        empty_obj=lambda: data_types.AnnotationInfoList(),
        starting_data_t=[
            (
                "AF",
                "A",
                "Value per alternate allele",
                "Float",
                "Allele frequency",
                None,
            ),
            ("DP", "1", "Single value", "Integer", "Total depth", None),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "chunk_id": "batch_1",
                "description": "Allele frequency",
                "key": "AF",
                "number": "A",
                "number_long": "Value per alternate allele",
                "run_id": "vcf",
                "val_type": "Float",
            },
            {
                "chunk_id": "batch_1",
                "description": "Total depth",
                "key": "DP",
                "number": "1",
                "number_long": "Single value",
                "run_id": "vcf",
                "val_type": "Integer",
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
    PQData(
        empty_obj=lambda: data_types.ParsedVariantList(),
        starting_data_t=[
            ("chr1", 1000, "A", ["G", "T"], "vrs-001", "BRCA1"),
            ("chr2", 2000, "C", ["T"], "vrs-002", "TP53"),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "alleles": ["G", "T"],
                "chrom": "chr1",
                "chunk_id": "batch_1",
                "gene": "BRCA1",
                "ref": "A",
                "run_id": "vcf",
                "start": 1000,
                "vrs_id": "vrs-001",
            },
            {
                "alleles": ["T"],
                "chrom": "chr2",
                "chunk_id": "batch_1",
                "gene": "TP53",
                "ref": "C",
                "run_id": "vcf",
                "start": 2000,
                "vrs_id": "vrs-002",
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
    PQData(
        empty_obj=lambda: data_types.SampleVariantList(),
        starting_data_t=[
            ("vrs-001", 0, 1, "SAMPLE_A"),
            ("vrs-002", 1, 1, "SAMPLE_B"),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "allele_1": 0,
                "allele_2": 1,
                "chunk_id": "batch_1",
                "run_id": "vcf",
                "sample_id": "SAMPLE_A",
                "vrs_id": "vrs-001",
            },
            {
                "allele_1": 1,
                "allele_2": 1,
                "chunk_id": "batch_1",
                "run_id": "vcf",
                "sample_id": "SAMPLE_B",
                "vrs_id": "vrs-002",
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
    PQData(
        empty_obj=lambda: data_types.AnnotationList(),
        starting_data_t=[
            ("vrs-001", "AF", None, 0.05, [], []),
            (
                "vrs-002",
                "CLNSIG",
                "Pathogenic",
                None,
                ["Pathogenic", "Likely_pathogenic"],
                [1.0, 2.0],
            ),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "chunk_id": "batch_1",
                "key": "AF",
                "run_id": "vcf",
                "val_arr_num": [],
                "val_arr_str": [],
                "val_num": 0.05000000074505806,
                "val_str": None,
                "vrs_id": "vrs-001",
            },
            {
                "chunk_id": "batch_1",
                "key": "CLNSIG",
                "run_id": "vcf",
                "val_arr_num": [1.0, 2.0],
                "val_arr_str": ["Pathogenic", "Likely_pathogenic"],
                "val_num": None,
                "val_str": "Pathogenic",
                "vrs_id": "vrs-002",
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
    PQData(
        empty_obj=lambda: data_types.VCFList([], [], [], []),
        starting_data_t=[
            (
                "test1.vcf.gz",
                datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC),
                "GRCh38",
                ["SAMPLE_A", "SAMPLE_B"],
            ),
            (
                "test2.vcf.gz",
                datetime.datetime(2026, 1, 2, tzinfo=datetime.UTC),
                "GRCh38",
                ["SAMPLE_C"],
            ),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "build": "GRCh38",
                "chunk_id": "batch_1",
                "date_parsed": datetime.date(2026, 1, 1),
                "file_name": "test1.vcf.gz",
                "run_id": "vcf",
                "sample_ids": ["SAMPLE_A", "SAMPLE_B"],
            },
            {
                "build": "GRCh38",
                "chunk_id": "batch_1",
                "date_parsed": datetime.date(2026, 1, 2),
                "file_name": "test2.vcf.gz",
                "run_id": "vcf",
                "sample_ids": ["SAMPLE_C"],
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
]


@pytest.mark.parametrize("data_obj", test_data)
def test_write_to_local_pq_round_trip(data_obj: PQData):
    with tempfile.TemporaryDirectory() as tmpdir:
        to_persist = populate_test_data(data_obj)
        pq_persist.uuid_gen = lambda: "test-uuid"
        pq_persist.root = tmpdir
        pq_persist.write_to_local_pq(to_persist, data_obj.vcf_name, data_obj.batch_id)
        table_dir = (
            pathlib.Path(tmpdir) / f"{to_persist.table_name()}_test-uuid.parquet"
        )
        read_table = pq.read_table(table_dir)
        actual_rows = read_table.to_pylist()
        assert actual_rows == data_obj.expected_data


def populate_test_data(
    data_obj: PQData,
) -> data_types.SchemaBackedDataObject | data_types.SchemaBackedDataDict:
    to_persist = data_obj.empty_obj()
    if isinstance(to_persist, data_types.SchemaBackedDataObject):
        for row in data_obj.starting_data_t:
            to_persist.add_row(row)
    else:
        to_persist.data = data_obj.starting_data_d
    return to_persist


@pytest.mark.parametrize("data_obj", test_data)
def test_write_to_s3_pq_round_trip(data_obj: PQData):
    bucket_name = "mock-genomics-bucket"
    with moto.mock_aws():
        s3_client = boto3.client("s3", region_name="us-east-1")
        s3_client.create_bucket(Bucket=bucket_name)
        pq_persist.s3 = s3_client
        pq_persist.bucket = bucket_name
        to_persist = populate_test_data(data_obj)
        pq_persist.uuid_gen = lambda: "test-uuid"

        pq_persist.write_to_s3_pq(to_persist, data_obj.vcf_name, data_obj.batch_id)

        s3_key = (
            f"{constants.S3_STAGING_PREFIX}/{to_persist.table_name()}/test-uuid.parquet"
        )
        get_resp = s3_client.get_object(Bucket=bucket_name, Key=s3_key)
        parquet_bytes = get_resp["Body"].read()

        actual_rows = pq.read_table(io.BytesIO(parquet_bytes)).to_pylist()
        assert actual_rows == data_obj.expected_data
