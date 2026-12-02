import boto3
import deltalake
import moto
import pyarrow.parquet as pq
from moto.moto_server import threaded_moto_server

from shared import constants, data_types, delta_persist


def sample_variants(genotype="0/1"):
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", genotype, [0, 1]))
    return rows


def expected_variant(vcf, genotype="0/1"):
    return {
        "vrs_id": "chr1-1000-A",
        "genotype": genotype,
        "sample_ids": [0, 1],
        constants.SHARED_COLUMNS_VCF_ID: vcf,
    }


def stage(monkeypatch, staging_root, rows, vcf):
    """Stage rows as a fresh local parquet table and return its directory."""
    monkeypatch.setattr(delta_persist, "root", str(staging_root))
    delta_persist.clear_local_pq([rows])
    delta_persist.write_to_local_pq(rows, "batch", vcf)
    return staging_root / rows.table_name()


def read_delta(uri):
    rows = deltalake.DeltaTable(uri).to_pyarrow_table().to_pylist()
    return sorted(rows, key=lambda row: row[constants.SHARED_COLUMNS_VCF_ID])


def test_write_to_local_pq(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = sample_variants()
    first = delta_persist.write_to_local_pq(rows, "chr1:1:2", "foo.vcf.gz")
    second = delta_persist.write_to_local_pq(rows, "chr1:3:4", "other.vcf.gz")

    assert first.parent == second.parent == tmp_path / rows.table_name()
    assert first != second
    actual = pq.read_table(tmp_path / rows.table_name()).to_pylist()
    assert sorted(actual, key=lambda row: row[constants.SHARED_COLUMNS_VCF_ID]) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("other.vcf.gz"),
    ]


def test_empty_batches_do_not_write(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = data_types.SampleVariantList()
    assert delta_persist.write_to_local_pq(rows, "batch", "foo.vcf.gz") == ""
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
    path = delta_persist.write_to_local_pq(rows, "batch", "foo.vcf.gz")
    actual = pq.read_table(path).to_pylist()[0]
    assert actual["identifier"] == record["identifier"]
    assert actual["subject"]["id"] == "patient-1"


def test_clear_local_pq(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = sample_variants()
    delta_persist.write_to_local_pq(rows, "batch", "foo.vcf.gz")

    delta_persist.clear_local_pq([rows, data_types.AnnotationList()])
    assert list(tmp_path.iterdir()) == []


def test_write_delta_table_replaces_rows_for_vcf(tmp_path, monkeypatch):
    staging = tmp_path / "staging"
    uri = str(tmp_path / "delta" / "sample_variant")
    column = data_types.SampleVariantList().clear_table_fields()

    for vcf in ["foo.vcf.gz", "other.vcf.gz"]:
        staged = stage(monkeypatch, staging, sample_variants(), vcf)
        delta_persist.write_delta_table(staged, uri, vcf, column)
    assert read_delta(uri) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("other.vcf.gz"),
    ]

    # Reprocessing a VCF replaces its rows and leaves other VCFs alone
    staged = stage(monkeypatch, staging, sample_variants("1/1"), "foo.vcf.gz")
    delta_persist.write_delta_table(staged, uri, "foo.vcf.gz", column)
    assert read_delta(uri) == [
        expected_variant("foo.vcf.gz", "1/1"),
        expected_variant("other.vcf.gz"),
    ]


def test_write_delta_table_appends_without_column(tmp_path, monkeypatch):
    staging = tmp_path / "staging"
    uri = str(tmp_path / "delta" / "sample_variant")

    for vcf in ["foo.vcf.gz", "foo.vcf.gz"]:
        staged = stage(monkeypatch, staging, sample_variants(), vcf)
        delta_persist.write_delta_table(staged, uri, vcf, None)
    assert read_delta(uri) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("foo.vcf.gz"),
    ]


def test_write_delta_table_s3(tmp_path, monkeypatch):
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
            s3 = boto3.client("s3", region_name="us-east-1", endpoint_url=endpoint)
            s3.create_bucket(Bucket="fake-bucket")
            uri = "s3://fake-bucket/delta/sample_variant"
            column = data_types.SampleVariantList().clear_table_fields()

            for vcf in ["foo.vcf.gz", "other.vcf.gz"]:
                staged = stage(monkeypatch, tmp_path, sample_variants(), vcf)
                delta_persist.write_delta_table(staged, uri, vcf, column)
            assert read_delta(uri) == [
                expected_variant("foo.vcf.gz"),
                expected_variant("other.vcf.gz"),
            ]
        finally:
            server.stop()
