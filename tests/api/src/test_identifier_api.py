import json
from pathlib import Path

import athena_query
import duckdb
import identifier_api
import pytest

SEED_SQL_PATH = Path(__file__).parent / "seed.sql"


@pytest.fixture(scope="module")
def duckdb_connection():
    connection = duckdb.connect()
    connection.execute('CREATE SCHEMA "default"')
    connection.execute(SEED_SQL_PATH.read_text())
    yield connection
    connection.close()


@pytest.mark.parametrize(
    "query_fn, expected",
    [
        (
            identifier_api.get_vcf_ids,
            [
                {"vcf_id": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz"},
                {"vcf_id": "pilot_study.vcf"},
            ],
        ),
        (
            identifier_api.get_sample_ids,
            [{"sample_id": "HG002_sample"}, {"sample_id": "HG003_sample"}],
        ),
        (identifier_api.get_annotation_ids, [{"key": "AF"}, {"key": "CLNSIG"}]),
    ],
)
def test_vcf_api(monkeypatch, duckdb_connection, query_fn, expected):
    def _duckdb_execute(
        cohort_id: str,
        query: str,
        params=None,
    ):
        result = duckdb_connection.execute(query, params or {})
        cols = [c[0] for c in result.description]
        rows = result.fetchall()
        result = [dict(zip(cols, row)) for row in rows]
        return json.dumps(result, default=str)

    monkeypatch.setattr(athena_query, "execute_athena_query", _duckdb_execute)
    result_json = query_fn("my_cohort")
    actual = json.loads(result_json)
    assert actual == expected


@pytest.mark.parametrize(
    "route, expected_code, method",
    [
        ("/{cohort_id}/identifier/annotation", 200, {"method": "get_annotation_ids"}),
        ("/{cohort_id}/identifier/sample", 200, {"method": "get_sample_ids"}),
        ("/{cohort_id}/identifier/vcf", 200, {"method": "get_vcf_ids"}),
    ],
)
def test_route(monkeypatch, route, expected_code, method):
    # Make each method return its name. I don't want them running.
    monkeypatch.setattr(identifier_api, method["method"], lambda _: method)
    actual = identifier_api.handle_identifier_query("my_cohort", route)
    assert actual["statusCode"] == expected_code
    assert actual["body"] == json.dumps(method)


def test_bad_route():
    actual = identifier_api.handle_identifier_query(
        "my_cohort", "/{cohort_id}/identifier/flurgendy"
    )
    assert actual["statusCode"] == 404
