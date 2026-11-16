import boto3
import deltalake
import moto
from moto.moto_server import threaded_moto_server

from shared import constants, data_types, delta_persist


def sample_variants():
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", "0/1", [0, 1]))
    return rows


def expected_variant(vcf):
    return {
        "vrs_id": "chr1-1000-A",
        "genotype": "0/1",
        "sample_ids": [0, 1],
        constants.SHARED_COLUMNS_VCF_ID: vcf,
    }


def test_local_append(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = sample_variants()
    path = delta_persist.write_to_local_delta(rows, "chr1:1:2", "foo.vcf.gz")
    assert path == tmp_path / rows.table_name()
    assert deltalake.DeltaTable(path).to_pyarrow_table().to_pylist() == [
        expected_variant("foo.vcf.gz")
    ]

    assert delta_persist.write_to_local_delta(rows, "chr1:3:4", "other.vcf.gz") == path
    actual = deltalake.DeltaTable(path).to_pyarrow_table().to_pylist()
    assert sorted(actual, key=lambda row: row[constants.SHARED_COLUMNS_VCF_ID]) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("other.vcf.gz"),
    ]


def test_empty_batches_do_not_write(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = data_types.SampleVariantList()
    assert delta_persist.write_to_local_delta(rows, "batch", "foo.vcf.gz") == ""
    assert delta_persist.write_to_s3_delta(rows, "batch", "foo.vcf.gz") == ""
    assert list(tmp_path.iterdir()) == []


def test_dictionary_rows_with_nested_schema(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    record = {
        "resourceType": "Specimen",
        "subject": {"id": "patient-1"},
        "identifier": [{"system": "hospital", "value": "sample-1"}],
        "_batch_number": 1,
        "_vcf_id": "foo.vcf.gz",
    }
    rows = data_types.SampleList([record])
    path = delta_persist.write_to_local_delta(rows, "batch", "foo.vcf.gz")
    actual = deltalake.DeltaTable(path).to_pyarrow_table().to_pylist()[0]
    assert actual["identifier"] == record["identifier"]
    assert actual["subject"]["id"] == "patient-1"


def test_s3_append(monkeypatch):
    with moto.mock_aws():
        server = threaded_moto_server.ThreadedMotoServer(
            ip_address="127.0.0.1", port=0, verbose=False
        )
        server.start()
        try:
            host, port = server.get_host_and_port()
            endpoint = f"http://{host}:{port}"
            monkeypatch.setenv("AWS_ENDPOINT_URL", endpoint)
            monkeypatch.setenv("AWS_ALLOW_HTTP", "true")
            monkeypatch.setenv("AWS_REGION", "us-east-1")
            monkeypatch.setattr(delta_persist, "bucket", "fake-bucket")
            s3 = boto3.client("s3", region_name="us-east-1", endpoint_url=endpoint)
            s3.create_bucket(Bucket="fake-bucket")
            rows = sample_variants()
            key = delta_persist.write_to_s3_delta(rows, "batch", "foo.vcf.gz")
            assert key == f"{constants.S3_STAGING_PREFIX}/{rows.table_name()}"
            assert delta_persist.write_to_s3_delta(rows, "batch", "other.vcf.gz") == key
            table = deltalake.DeltaTable(f"s3://fake-bucket/{key}")
            actual = table.to_pyarrow_table().to_pylist()
            assert sorted(
                actual, key=lambda row: row[constants.SHARED_COLUMNS_VCF_ID]
            ) == [
                expected_variant("foo.vcf.gz"),
                expected_variant("other.vcf.gz"),
            ]
        finally:
            server.stop()
