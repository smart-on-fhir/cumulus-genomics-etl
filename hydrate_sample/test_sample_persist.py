import tempfile
import unittest

import duckdb

import pyarrow.parquet as pq

from sample_persist import persist_samples_to_disk
from sample_query import _create_sample_shell


class Persist(unittest.TestCase):
    def test_persist_samples(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
            rows = [_create_sample_shell()]
            rows[0]['note'] = 'I am a note'
            rows[0]['subject']['reference'] = '0123456789abcdef'
            rows[0]['identifier'][0]['value'] = 'B8E2838B-8ECA-3E95-E053-DC90240A9212'
            parquet_out = persist_samples_to_disk(rows, tmp)
            actual_rows = pq.read_table(parquet_out).to_pylist()
            self.assertEqual(rows, actual_rows)

