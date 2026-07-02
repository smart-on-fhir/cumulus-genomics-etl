import os
import tempfile
import unittest

import pyarrow.parquet as pq

from shared.data_types import SampleVariantList
from shared.persist import Database


class Persistence(unittest.TestCase):
    def test_create_file_name(self):
        db = Database("fake_bucket", None, "/tmp/")
        actual = db._construct_fs_path("sample", "vcf", "chr1")
        expected = "/tmp/sample/vcf/chr1.parquet"
        self.assertEqual(expected, actual)

    def test_create_s3_file_name(self):
        db = Database("fake_bucket", None, "/tmp/")
        actual = db._construct_s3_key("sample_variant", "foo.vcf.gz", "chr1:1-1000_0")
        expected = "sample_variant/foo.vcf.gz/chr1:1-1000_0.parquet"
        self.assertEqual(expected, actual)

    def test_write_to_fs(self):
        rows_before: SampleVariantList = SampleVariantList()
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
            db = Database("fake_bucket", None, tmpdir)
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            rows_after = pq.read_table(
                os.path.join(tmpdir, "sample_variant")
            ).to_pylist()

        expected_after = [
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE1",
            },
            {
                "allele_1": 1,
                "allele_2": 2,
                "vrs_id": "chr1-1000-A",
                "sample_id": "SAMPLE2",
            },
            {
                "allele_1": 0,
                "allele_2": 0,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE1",
            },
            {
                "allele_1": 0,
                "allele_2": 1,
                "vrs_id": "chr2-2000-G",
                "sample_id": "SAMPLE2",
            },
        ]
        self.assertEqual(expected_after, rows_after)

    def test_do_not_write_empty(self):
        rows_before = SampleVariantList()
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database("fake_bucket", None, tmpdir)
            db.write_to_fs(rows_before, "foo.vcf.gz", "chr1:1:2")
            self.assertEqual(0, len(os.listdir(tmpdir)))
