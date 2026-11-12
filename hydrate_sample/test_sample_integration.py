import io
import tempfile
from pathlib import Path

import boto3
import moto
import pyarrow.parquet as pq
from moto.moto_server import threaded_moto_server

from hydrate_sample import sample_lambda, sample_query
from shared import constants, data_types, iceberg_persist


def test_persist_samples():
    with tempfile.TemporaryDirectory() as tmp:
        shell = sample_query._create_sample_shell()
        shell["note"] = "I am a note"
        shell["subject"]["reference"] = "0123456789abcdef"
        shell["identifier"][0]["value"] = "B8E2838B-8ECA-3E95-E053-DC90240A9212"
        shell["identifier"][1]["value"] = "0"
        shell["_vcf_id"] = "my_vcf"
        sample = data_types.SampleList([shell])
        db = iceberg_persist.Database("", None, tmp)
        db.write_to_fs_iceberg(sample, "", "my_vcf")
        if db.catalog is None:
            assert False, "Catalog is None, cannot load table"
        table = db.catalog.load_table(f"default.{constants.GENOMICS_DB_PREFIX}sample")
        after = table.scan().to_arrow().to_pylist()[0]
        assert shell == after


def test_hydrate_deidentify_and_persist_samples(monkeypatch):
    """Hydrate SQS sample records using example mappings and persist to S3."""
    server = threaded_moto_server.ThreadedMotoServer(ip_address="127.0.0.1", port=5002)
    server.start()
    endpoint = "http://127.0.0.1:5002"

    try:
        with moto.mock_aws():
            s3 = boto3.client("s3", region_name="us-east-1", endpoint_url=endpoint)
            athena_bucket = "test-athena-output"
            mapping_bucket = "test-sample-mappings"
            s3.create_bucket(Bucket=athena_bucket)
            s3.create_bucket(Bucket=mapping_bucket)

            config_dir = Path("cloud_formation/cloud_config")
            athena_mapping_key = "mrn_to_anon_id.example.csv"
            sample_mapping_key = "mrn_to_sample_id.example.csv"
            s3.upload_file(
                str(config_dir / athena_mapping_key), mapping_bucket, athena_mapping_key
            )
            s3.upload_file(
                str(config_dir / sample_mapping_key), mapping_bucket, sample_mapping_key
            )

            monkeypatch.setenv("ATHENA_OUTPUT_BUCKET", athena_bucket)
            monkeypatch.setenv("ATHENA_MAPPING_CSV_PATH", athena_mapping_key)
            monkeypatch.setenv("MRN_MAPPING_CSV_PATH", sample_mapping_key)
            monkeypatch.setenv("MAPPING_BUCKET", mapping_bucket)
            monkeypatch.setattr(sample_lambda, "s3", s3)
            monkeypatch.setattr(sample_lambda.pq_persist, "bucket", athena_bucket)
            monkeypatch.setattr(sample_lambda.pq_persist, "s3", s3)
            monkeypatch.setattr(
                sample_lambda.pq_persist, "uuid_gen", lambda: "test-uuid"
            )

            event = {
                "Records": [
                    {
                        constants.SQS_MESSAGE_BODY: data_types.SampleBatch(
                            build="GRCh38",
                            vcf="foo.bar.vcf.gz",
                            batch_num=1,
                            sample_ids=[
                                data_types.SampleIndexPair(
                                    sample_id="my_sample", sample_index=0
                                ),
                                data_types.SampleIndexPair(
                                    sample_id="your_sample", sample_index=1
                                ),
                            ],
                        ).model_dump_json()
                    }
                ]
            }
            sample_lambda.lambda_handler(event, None)
            sample_pq = s3.get_object(
                Bucket=athena_bucket,
                Key=(
                    f"{constants.S3_STAGING_PREFIX}/"
                    f"{constants.GENOMICS_DB_PREFIX}sample/test-uuid.parquet"
                ),
            )
            parquet_bytes = sample_pq["Body"].read()

            actual_rows = pq.read_table(io.BytesIO(parquet_bytes)).to_pylist()
            assert actual_rows == [
                {
                    "resourceType": "Specimen",
                    "status": "available",
                    "receivedTime": "2020-01-01",
                    "note": (
                        "DNA sequencing data from sample ID my_sample in VCF "
                        "foo.bar.vcf.gz with build GRCh38"
                    ),
                    "subject": {
                        "id": None,
                        "display": None,
                        "type": None,
                        "reference": "foo_anon_id_foo",
                    },
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "my_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "0",
                        },
                    ],
                    "_batch_number": 1,
                    "_vcf_id": "foo.bar.vcf.gz",
                },
                {
                    "resourceType": "Specimen",
                    "status": "available",
                    "receivedTime": None,
                    "note": (
                        "DNA sequencing data from sample ID your_sample in VCF "
                        "foo.bar.vcf.gz with build GRCh38"
                    ),
                    "subject": {
                        "id": None,
                        "display": None,
                        "type": None,
                        "reference": "bar_anon_id_bar",
                    },
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "your_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "1",
                        },
                    ],
                    "_batch_number": 1,
                    "_vcf_id": "foo.bar.vcf.gz",
                },
            ]
    finally:
        server.stop()
