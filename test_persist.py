import os
import tempfile
import unittest
from datetime import datetime

import pyarrow.parquet as pq

from parse_vcf import SampleVariant
from persist import Database



class Persistence(unittest.TestCase):
    def test_create_file_name(self):
        db = Database('fake_bucket', None, '/tmp/')
        actual = db._construct_fs_path("sample")
        expected_start = "/tmp/sample/" + datetime.now().strftime("%Y-%m-%d")
        self.assertTrue(actual.startswith(expected_start))

    def test_create_s3_file_name(self):
        db = Database('fake_bucket', None, '/tmp/')
        actual = db._construct_s3_key("sample_variant")
        expected_start = "sample_variant/" + datetime.now().strftime("%Y-%m-%d")
        self.assertTrue(actual.startswith(expected_start))


    def test_write_to_fs(self):
        rows_before = [
            SampleVariant('chr1-1000-A', 0, 1, 'SAMPLE1'),
            SampleVariant('chr1-1000-A', 1, 2, 'SAMPLE2'),
            SampleVariant('chr2-2000-G', 0, 0, 'SAMPLE1'),
            SampleVariant('chr2-2000-G', 0, 1, 'SAMPLE2')
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database('fake_bucket', None, tmpdir)
            db.write_to_fs(rows_before)
            rows_after = pq.read_table(os.path.join(tmpdir, 'sample_variant')).to_pylist()

        rows_before = [r.dict() for r in rows_before]
        self.assertEqual(rows_before, rows_after)

    def test_do_not_write_empty(self):
        rows_before = []
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database('fake_bucket', None, tmpdir)
            db.write_to_fs(rows_before)
            self.assertEqual(0, len(os.listdir(tmpdir)))