import os
import tempfile
import unittest

import boto3
import moto
from moto.moto_server import threaded_moto_server
from pyiceberg.catalog import glue

from shared import constants, data_types, persist

MOTO_SERVER_IP = "127.0.0.1"
MOTO_SERVER_PORT = 5000
server = threaded_moto_server.ThreadedMotoServer(
    ip_address=MOTO_SERVER_IP, port=MOTO_SERVER_PORT
)
server.start()


class Persistence(unittest.TestCase):
    def test_write_to_s3(self):
        rows_before: data_types.SampleVariantList = data_types.SampleVariantList()
        rows_before.vrs_ids = [
            "chr1-1000-A",
            "chr1-1000-A",
            "chr2-2000-G",
            "chr2-2000-G",
        ]
        rows_before.allele_1 = [0, 1, 0, 0]
        rows_before.allele_2 = [1, 2, 0, 1]
        rows_before.sample_ids = ["SAMPLE1", "SAMPLE2", "SAMPLE1", "SAMPLE2"]

        with moto.mock_aws():
            s3 = boto3.client(
                "s3",
                region_name="us-east-1",
                endpoint_url=f"http://{MOTO_SERVER_IP}:{MOTO_SERVER_PORT}",
            )
            s3.create_bucket(Bucket="fake_bucket")
            db = persist.Database("fake_bucket", s3, "/tmp/")
            db.catalog = glue.GlueCatalog(
                "test_catalog",
                warehouse="s3://fake_bucket/warehouse",
                **{
                    "s3.endpoint": f"http://{MOTO_SERVER_IP}:{MOTO_SERVER_PORT}",
                    "s3.region": "us-east-1",
                    "s3.asynchronous": "false",
                    "py-io-impl": "pyiceberg.io.pyarrow.PyArrowFileIO",
                },
            )
            db.catalog.create_namespace_if_not_exists("default")

            db.write_to_s3(rows_before, "chr1:1:2", "foo.vcf.gz")
            table = db.catalog.load_table("default.sample_variant")
            rows_after = table.scan().to_arrow().to_pylist()

        expected_after = [
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE1",
                constants.SHARED_COLUMNS_RUN_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:2",
            },
            {
                "allele_1": 1,
                "allele_2": 2,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE2",
                constants.SHARED_COLUMNS_RUN_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:2",
            },
            {
                "allele_1": 0,
                "allele_2": 0,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE1",
                constants.SHARED_COLUMNS_RUN_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:2",
            },
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE2",
                constants.SHARED_COLUMNS_RUN_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:2",
            },
        ]
        self.assertEqual(expected_after, rows_after)

    def test_write_to_fs(self):
        rows_before: data_types.SampleVariantList = data_types.SampleVariantList()
        rows_before.vrs_ids = [
            "chr1-1000-A",
            "chr1-1000-A",
            "chr2-2000-G",
            "chr2-2000-G",
        ]
        rows_before.allele_1 = [0, 1, 0, 0]
        rows_before.allele_2 = [1, 2, 0, 1]
        rows_before.sample_ids = ["SAMPLE1", "SAMPLE2", "SAMPLE1", "SAMPLE2"]
        with tempfile.TemporaryDirectory() as tmpdir:
            db = persist.Database("fake_bucket", None, tmpdir)
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            if db.catalog is None:
                self.fail("Catalog is None, cannot load table")
            table = db.catalog.load_table("default.sample_variant")
            rows_after = table.scan().to_arrow().to_pylist()

        expected_after = [
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE1",
                constants.SHARED_COLUMNS_CHUNK_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_RUN_ID: "chr1:1:2",
            },
            {
                "allele_1": 1,
                "allele_2": 2,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE2",
                constants.SHARED_COLUMNS_CHUNK_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_RUN_ID: "chr1:1:2",
            },
            {
                "allele_1": 0,
                "allele_2": 0,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE1",
                constants.SHARED_COLUMNS_CHUNK_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_RUN_ID: "chr1:1:2",
            },
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE2",
                constants.SHARED_COLUMNS_CHUNK_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_RUN_ID: "chr1:1:2",
            },
        ]
        self.assertEqual(expected_after, rows_after)

    def test_should_update_data(self):
        rows_before: data_types.SampleVariantList = data_types.SampleVariantList()
        rows_before.vrs_ids = ["chr1-1000-A"]
        rows_before.allele_1 = [0]
        rows_before.allele_2 = [1]
        rows_before.sample_ids = ["SAMPLE1"]
        with tempfile.TemporaryDirectory() as tmpdir:
            db = persist.Database("fake_bucket", None, tmpdir)
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            # change col value, should be replaced, not appended
            rows_before.vrs_ids = ["chr1-1000-B"]
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            if db.catalog is None:
                self.fail("Catalog is None, cannot load table")
            table = db.catalog.load_table("default.sample_variant")
            rows_after = table.scan().to_arrow().to_pylist()

        expected_after = [
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr1-1000-B",
                "sample_id": "SAMPLE1",
                constants.SHARED_COLUMNS_CHUNK_ID: "foo.vcf.gz",
                constants.SHARED_COLUMNS_RUN_ID: "chr1:1:2",
            },
        ]
        self.assertEqual(expected_after, rows_after)

    def test_do_not_write_empty(self):
        rows_before = data_types.SampleVariantList()
        with tempfile.TemporaryDirectory() as tmpdir:
            db = persist.Database("fake_bucket", None, tmpdir)
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            db_files = os.listdir(
                f"{tmpdir}/sample_variant/warehouse/default/sample_variant/"
            )
            # we still want metadata, but no actual parquets
            self.assertEqual(["metadata"], db_files)
