import boto3
import deltalake
import moto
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


def parsed_variants(*rows):
    variants = data_types.ParsedVariantList()
    for vrs_id, gene in rows:
        variants.add_row(("chr1", 1000, "A", ["A", "T"], vrs_id, gene))
    return variants


def read_delta(uri):
    rows = deltalake.DeltaTable(uri).to_pyarrow_table(engine="datafusion").to_pylist()
    return sorted(rows, key=lambda row: row[constants.SHARED_COLUMNS_VCF_ID])


def test_write_batch_to_delta_appends(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = sample_variants()
    delta_persist.write_batch_to_delta(rows, "chr1:1:2", "foo.vcf.gz")
    delta_persist.write_batch_to_delta(rows, "chr1:3:4", "other.vcf.gz")

    assert read_delta(tmp_path / rows.table_name()) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("other.vcf.gz"),
    ]


def test_empty_batches_do_not_write(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = data_types.SampleVariantList()
    delta_persist.write_batch_to_delta(rows, "batch", "foo.vcf.gz")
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
    delta_persist.write_batch_to_delta(rows, "batch", "foo.vcf.gz")
    uri = tmp_path / rows.table_name()
    actual = deltalake.DeltaTable(uri).to_pyarrow_table().to_pylist()[0]
    assert actual["identifier"] == record["identifier"]
    assert actual["subject"]["id"] == "patient-1"


def test_compact_table_merges_batches(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    rows = sample_variants()
    for batch in ["chr1:1:2", "chr1:3:4"]:
        delta_persist.write_batch_to_delta(rows, batch, "foo.vcf.gz")
    uri = str(tmp_path / rows.table_name())

    assert delta_persist.compact_table(uri)
    assert len(deltalake.DeltaTable(uri).file_uris()) == 1
    assert read_delta(uri) == [
        expected_variant("foo.vcf.gz"),
        expected_variant("foo.vcf.gz"),
    ]


def test_write_batch_to_delta_appends_by_partition(tmp_path, monkeypatch):
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))
    for vcf, rows in [
        ("foo.vcf.gz", parsed_variants(("vrs.A", "OLD"), ("vrs.B", "GENE_B"))),
        ("other.vcf.gz", parsed_variants(("vrs.A", "NEW"), ("vrs.C", "GENE_C"))),
    ]:
        delta_persist.write_batch_to_delta(rows, "batch", vcf)

    # vrs.A is shared by both VCFs, and each VCF's copy is kept
    uri = tmp_path / data_types.ParsedVariantList().table_name()
    actual = deltalake.DeltaTable(uri).to_pyarrow_table(engine="datafusion").to_pylist()
    assert sorted((row["vrs_id"], row["gene"]) for row in actual) == [
        ("vrs.A", "NEW"),
        ("vrs.A", "OLD"),
        ("vrs.B", "GENE_B"),
        ("vrs.C", "GENE_C"),
    ]


def test_write_batch_to_delta_s3(monkeypatch):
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
            monkeypatch.setattr(delta_persist, "root", "s3://fake-bucket/delta")

            for vcf in ["foo.vcf.gz", "other.vcf.gz"]:
                delta_persist.write_batch_to_delta(sample_variants(), "batch", vcf)
            uri = (
                f"s3://fake-bucket/delta/{data_types.SampleVariantList().table_name()}"
            )
            assert read_delta(uri) == [
                expected_variant("foo.vcf.gz"),
                expected_variant("other.vcf.gz"),
            ]
        finally:
            server.stop()
