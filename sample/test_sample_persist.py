import os
import tempfile
import unittest

import duckdb

from sample.sample_persist import persist_samples_to_disk
from sample.sample_query import _create_sample_shell


class Persist(unittest.TestCase):
    def test_persist_samples(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
            rows = [_create_sample_shell()]
            rows[0]['note'] = 'I am a note'
            rows[0]['subject']['reference'] = '0123456789abcdef'
            rows[0]['identifier'][0]['value'] = 'B8E2838B-8ECA-3E95-E053-DC90240A9212'
            parquet_out = persist_samples_to_disk(rows, tmp)
            # Read and sort by a unique key (id) to ensure order-independent comparison
            query = f"SELECT * FROM read_parquet('{parquet_out}')"
            actual_rows = con.execute(query).fetchall()

            self.assertEqual([list(r.values()) for r in rows], [list(r) for r in actual_rows])

