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
                "description": "Allele frequency",
                "key": "AF",
                "number": "A",
                "number_long": "Value per alternate allele",
                "val_type": "Float",
            },
            {
                "description": "Total depth",
                "key": "DP",
                "number": "1",
                "number_long": "Single value",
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
                "gene": "BRCA1",
                "ref": "A",
                "start": 1000,
                "vrs_id": "vrs-001",
            },
            {
                "alleles": ["T"],
                "chrom": "chr2",
                "gene": "TP53",
                "ref": "C",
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
            ("vrs-001", "0/1", [0]),
            ("vrs-002", "1/1", [1]),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "genotype": "0/1",
                "vcf_id": "vcf",
                "sample_ids": [0],
                "vrs_id": "vrs-001",
            },
            {
                "genotype": "1/1",
                "vcf_id": "vcf",
                "sample_ids": [1],
                "vrs_id": "vrs-002",
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
    PQData(
        empty_obj=lambda: data_types.AnnotationList(),
        starting_data_t=[
            ("vrs-001", "AF", [], [0.05]),
            (
                "vrs-002",
                "CLNSIG",
                ["Pathogenic"],
                [],
            ),
        ],
        starting_data_d=[],
        expected_data=[
            {
                "key": "AF",
                "val_arr_num": [0.05000000074505806],
                "val_arr_str": [],
                "vrs_id": "vrs-001",
            },
            {
                "key": "CLNSIG",
                "val_arr_num": [],
                "val_arr_str": ["Pathogenic"],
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
                "date_parsed": datetime.date(2026, 1, 1),
                "file_name": "test1.vcf.gz",
                "sample_ids": ["SAMPLE_A", "SAMPLE_B"],
            },
            {
                "build": "GRCh38",
                "date_parsed": datetime.date(2026, 1, 2),
                "file_name": "test2.vcf.gz",
                "sample_ids": ["SAMPLE_C"],
            },
        ],
        vcf_name="vcf",
        batch_id="batch_1",
    ),
]


@pytest.mark.parametrize("data_obj", test_data)
def test_write_to_local_pq_round_trip(data_obj: PQData, monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        to_persist = populate_test_data(data_obj)
        monkeypatch.setattr(pq_persist, "uuid_gen", lambda: "test-uuid")
        monkeypatch.setattr(pq_persist, "root", tmpdir, raising=False)
        monkeypatch.setattr(pq_persist, "iceberg_schemas", {})
        pq_persist.write_to_local_pq(to_persist, data_obj.batch_id, data_obj.vcf_name)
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
def test_write_to_s3_pq_round_trip(data_obj: PQData, monkeypatch, tmp_path):
    bucket_name = "mock-genomics-bucket"
    with moto.mock_aws():
        s3_client = boto3.client("s3", region_name="us-east-1")
        s3_client.create_bucket(Bucket=bucket_name)
        monkeypatch.setattr(pq_persist, "s3", s3_client, raising=False)
        monkeypatch.setattr(pq_persist, "bucket", bucket_name, raising=False)
        monkeypatch.setattr(pq_persist, "iceberg_schemas", {})
        # pyiceberg's S3 filesystem bypasses moto, so source the schema locally
        monkeypatch.setattr(pq_persist, "root", str(tmp_path), raising=False)
        monkeypatch.setattr(
            pq_persist, "schema_from_s3_iceberg", pq_persist.schema_from_local_iceberg
        )
        to_persist = populate_test_data(data_obj)
        monkeypatch.setattr(pq_persist, "uuid_gen", lambda: "test-uuid")

        pq_persist.write_to_s3_pq(to_persist, data_obj.batch_id, data_obj.vcf_name)

        s3_key = (
            f"{constants.S3_STAGING_PREFIX}/{to_persist.table_name()}/test-uuid.parquet"
        )
        get_resp = s3_client.get_object(Bucket=bucket_name, Key=s3_key)
        parquet_bytes = get_resp["Body"].read()

        actual_rows = pq.read_table(io.BytesIO(parquet_bytes)).to_pylist()
        assert actual_rows == data_obj.expected_data
