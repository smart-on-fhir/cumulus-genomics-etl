import json
import re
from pathlib import Path

import athena_query
import duckdb
import pytest
from variant_api import (
    RequestParams,
    query_annotation,
    query_annotation_info,
    query_sample_variant,
    query_variant,
    query_vcf,
)

SEED_SQL_PATH = Path(__file__).parent / "seed.sql"


@pytest.fixture(scope="module")
def duckdb_connection():
    connection = duckdb.connect()
    connection.execute('CREATE SCHEMA "default"')
    connection.execute(SEED_SQL_PATH.read_text())
    yield connection
    connection.close()


@pytest.mark.parametrize(
    "query_fn, request_params, expected",
    [
        (
            query_sample_variant,
            RequestParams(
                vcf_id=None,
                annotation_key=None,
                vrs_id="vrs.12345",
                sample_id="HG002_sample",
                annotations=[],
                variant_filter=None,
                offset=0,
                limit=10,
            ),
            [
                {
                    "genotype": "0/1",
                    "alt": ["G", "A"],
                    "chrom": "chr17",
                    "ref": "G",
                    "sample_id": "HG002_sample",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
        ),
        (
            query_variant,
            RequestParams(
                vcf_id=None,
                annotation_key=None,
                vrs_id="vrs.12345",
                sample_id=None,
                annotations=[],
                variant_filter=None,
                offset=0,
                limit=10,
            ),
            [
                {
                    "vrs_id": "vrs.12345",
                    "chrom": "chr17",
                    "start": 43044295,
                    "ref": "G",
                    "alt": ["G", "A"],
                }
            ],
        ),
        (
            query_vcf,
            RequestParams(
                vcf_id="cohort_2026_01.vcf.gz",
                annotation_key=None,
                vrs_id=None,
                sample_id=None,
                annotations=[],
                variant_filter=None,
                offset=0,
                limit=10,
            ),
            [
                {
                    "build": "GRCh38",
                    "date_parsed": "2026-09-01",
                    "file_name": "cohort_2026_01.vcf.gz",
                    "sample_ids": ["HG002_sample", "HG003_sample"],
                }
            ],
        ),
        (
            query_annotation,
            RequestParams(
                vcf_id=None,
                annotation_key="gene_symbol",
                vrs_id="vrs.12345",
                sample_id=None,
                annotations=[],
                variant_filter=None,
                offset=0,
                limit=10,
            ),
            [
                {
                    "vrs_id": "vrs.12345",
                    "key": "gene_symbol",
                    "val_arr_str": ["BRCA1", "RNF53"],
                }
            ],
        ),
        (
            query_annotation_info,
            RequestParams(
                vcf_id=None,
                annotation_key="AF",
                vrs_id=None,
                sample_id=None,
                annotations=[],
                variant_filter=None,
                offset=0,
                limit=10,
            ),
            [
                {
                    "key": "AF",
                    "number": "A",
                    "number_long": "1",
                    "val_type": "Float",
                    "description": "Allele Frequency among Alt Alleles",
                }
            ],
        ),
    ],
)
def test_query_sample_variant_duckdb(
    monkeypatch, duckdb_connection, query_fn, request_params, expected
):
    def _duckdb_execute(
        query: str,
        params=None,
    ):
        duckdb_query = query.replace("default.", '"default".')
        duckdb_query = re.sub(r":([a-z_][a-z0-9_]*)", r"$\1", duckdb_query)
        result = duckdb_connection.execute(duckdb_query, params or {})
        cols = [c[0] for c in result.description]
        rows = result.fetchall()
        result = [dict(zip(cols, row)) for row in rows]
        return json.dumps(result, default=str)

    monkeypatch.setattr(athena_query, "execute_athena_query", _duckdb_execute)
    result_json = query_fn(request_params)
    actual = json.loads(result_json)
    assert actual == expected
