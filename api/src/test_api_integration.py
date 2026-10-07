import json
import re
from pathlib import Path

import athena_query
import duckdb
import pytest
import sqlglot
from async_job import query_builder, query_data_types
from vcf_api import (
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
                cohort_id="default",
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
                cohort_id="default",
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
                cohort_id="default",
                vcf_id="SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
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
                    "file_name": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
                    "sample_ids": ["HG002_sample", "HG003_sample"],
                }
            ],
        ),
        (
            query_annotation,
            RequestParams(
                cohort_id="default",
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
                    "val_arr_num": [],
                }
            ],
        ),
        (
            query_annotation_info,
            RequestParams(
                cohort_id="default",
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
def test_vcf_api(monkeypatch, duckdb_connection, query_fn, request_params, expected):
    def _duckdb_execute(
        cohort_id: str,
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


@pytest.mark.parametrize(
    "table, query_obj, expected, count",
    [
        pytest.param(
            "variant",
            query_data_types.VariantQuery(vrs_ids=["vrs.12345", "vrs.67890"], limit=1),
            [
                {
                    "alleles": ["G", "A"],
                    "chrom": "chr17",
                    "gene": "BRCA1",
                    "ref": "G",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
            2,
            id="vrs_ids",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                vrs_ids=["vrs.12345", "vrs.67890"], limit=1, offset=1
            ),
            [
                {
                    "alleles": ["T", "C", "G"],
                    "chrom": "chr13",
                    "gene": "BRCA2",
                    "ref": "T",
                    "start": 32315474,
                    "vrs_id": "vrs.67890",
                }
            ],
            2,
            id="vrs_ids",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(vrs_ids=["vrs.12345"]),
            [
                {
                    "alleles": ["G", "A"],
                    "chrom": "chr17",
                    "gene": "BRCA1",
                    "ref": "G",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
            1,
            id="vrs_ids",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                regions=[
                    query_data_types.Region(
                        chromosome="chr17", start=43044294, end=43044296
                    )
                ]
            ),
            [
                {
                    "alleles": ["G", "A"],
                    "chrom": "chr17",
                    "gene": "BRCA1",
                    "ref": "G",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
            1,
            id="regions",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(genes=["BRCA1"]),
            [
                {
                    "alleles": ["G", "A"],
                    "chrom": "chr17",
                    "gene": "BRCA1",
                    "ref": "G",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
            1,
            id="genes",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                frequency=query_data_types.NumericPredicate(value=0.1, operator=">")
            ),
            [],
            0,
            id="frequency",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(pathogenicity=["Pathogenic"]),
            [],
            0,
            id="pathogenicity",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                annotations=[
                    query_data_types.StringAnnotation(
                        key="gene_symbol", value=["BRCA1"]
                    )
                ]
            ),
            [
                {
                    "alleles": ["G", "A"],
                    "chrom": "chr17",
                    "gene": "BRCA1",
                    "ref": "G",
                    "start": 43044295,
                    "vrs_id": "vrs.12345",
                }
            ],
            1,
            id="string_annotation",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                annotations=[
                    query_data_types.NumericAnnotation(
                        key="allele_frequency", value=0.004, operator=">"
                    )
                ]
            ),
            [
                {
                    "alleles": ["T", "C", "G"],
                    "chrom": "chr13",
                    "gene": "BRCA2",
                    "ref": "T",
                    "start": 32315474,
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="numeric_annotation",
        ),
        pytest.param(
            "sample",
            query_data_types.VariantQuery(vrs_ids=["vrs.12345"]),
            [
                {
                    "_batch_number": 1,
                    "_vcf_id": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "HG002_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "0",
                        },
                    ],
                    "note": "DNA sequencing data from sample ID SYNTH_F001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38",
                    "receivedTime": "2026-01-01",
                    "resourceType": "Specimen",
                    "status": "available",
                    "subject": {
                        "display": None,
                        "id": None,
                        "reference": "08fc9d15-9725-4e4e-89a0-fd47f7626a99",
                        "type": None,
                    },
                }
            ],
            1,
            id="sample_table",
        ),
        pytest.param(
            "annotation",
            query_data_types.VariantQuery(vrs_ids=["vrs.12345"]),
            [
                {
                    "key": "gene_symbol",
                    "val_arr_num": [],
                    "val_arr_str": ["BRCA1", "RNF53"],
                    "vrs_id": "vrs.12345",
                }
            ],
            1,
            id="annotation_table",
        ),
        pytest.param(
            "sample",
            # we're verifying that a query that matches 1 sample multiple times doesn't result in
            # duplicate rows.
            # This query matches to two sample_variants, but both for the same sample
            query_data_types.VariantQuery(
                vrs_ids=["vrs.12345", "vrs.67890"], genotypes=["0/1"]
            ),
            [
                {
                    "_batch_number": 1,
                    "_vcf_id": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "HG002_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "0",
                        },
                    ],
                    "note": "DNA sequencing data from sample ID SYNTH_F001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38",
                    "receivedTime": "2026-01-01",
                    "resourceType": "Specimen",
                    "status": "available",
                    "subject": {
                        "display": None,
                        "id": None,
                        "reference": "08fc9d15-9725-4e4e-89a0-fd47f7626a99",
                        "type": None,
                    },
                }
            ],
            1,
            id="sample_table",
        ),
        # genotype queries are a bit odd because they're associated with individual samples, not variants
        # I want to test that we're filtering properly by querying for a variant that does exist,
        # but for a genotype that has no samples for that variant. This should result in 0 variants
        # returned.
        pytest.param(
            "variant",
            query_data_types.VariantQuery(vrs_ids=["vrs.12345"], genotypes=["-1/-1"]),
            [],
            0,
            id="vrs_ids",
        ),
        pytest.param(
            "sample",
            query_data_types.VariantQuery(
                sample_ids=["HG002_sample"],
            ),
            [
                {
                    "_batch_number": 1,
                    "_vcf_id": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "HG002_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "0",
                        },
                    ],
                    "note": "DNA sequencing data from sample ID SYNTH_F001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38",
                    "receivedTime": "2026-01-01",
                    "resourceType": "Specimen",
                    "status": "available",
                    "subject": {
                        "display": None,
                        "id": None,
                        "reference": "08fc9d15-9725-4e4e-89a0-fd47f7626a99",
                        "type": None,
                    },
                }
            ],
            1,
            id="sample_ids",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                sample_ids=["HG003_sample"],
            ),
            [
                {
                    "alleles": ["T", "C", "G"],
                    "chrom": "chr13",
                    "gene": "BRCA2",
                    "ref": "T",
                    "start": 32315474,
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="sample_ids_variant",
        ),
        pytest.param(
            "annotation",
            query_data_types.VariantQuery(
                sample_ids=["HG003_sample"],
            ),
            [
                {
                    "key": "allele_frequency",
                    "val_arr_num": [
                        0.00419999985024333,
                        0.0038999998942017555,
                        0.0044999998062849045,
                    ],
                    "val_arr_str": [],
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="sample_ids_annotation",
        ),
        pytest.param(
            "sample",
            query_data_types.VariantQuery(
                patient_refs=["08fc9d15-9725-4e4e-89a0-fd47f7626a99"],
            ),
            [
                {
                    "_batch_number": 1,
                    "_vcf_id": "SYNTH_COHORT_10_JOINT.annotated.vcf.gz",
                    "identifier": [
                        {
                            "system": "http://lab-info-system.org/specimens",
                            "value": "HG002_sample",
                        },
                        {
                            "system": "http://internal.invalid/vcf-sample-index",
                            "value": "0",
                        },
                    ],
                    "note": "DNA sequencing data from sample ID SYNTH_F001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38",
                    "receivedTime": "2026-01-01",
                    "resourceType": "Specimen",
                    "status": "available",
                    "subject": {
                        "display": None,
                        "id": None,
                        "reference": "08fc9d15-9725-4e4e-89a0-fd47f7626a99",
                        "type": None,
                    },
                }
            ],
            1,
            id="patient_refs",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                patient_refs=["a8b5ff8b-0076-4ef5-ae41-b741ee3b16a4"],
            ),
            [
                {
                    "alleles": ["T", "C", "G"],
                    "chrom": "chr13",
                    "gene": "BRCA2",
                    "ref": "T",
                    "start": 32315474,
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="patient_ref_variant",
        ),
        pytest.param(
            "annotation",
            query_data_types.VariantQuery(
                patient_refs=["a8b5ff8b-0076-4ef5-ae41-b741ee3b16a4"],
            ),
            [
                {
                    "key": "allele_frequency",
                    "val_arr_num": [
                        0.00419999985024333,
                        0.0038999998942017555,
                        0.0044999998062849045,
                    ],
                    "val_arr_str": [],
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="patient_ref_annotation",
        ),
        pytest.param(
            "variant",
            query_data_types.VariantQuery(
                patient_refs=["a8b5ff8b-0076-4ef5-ae41-b741ee3b16a4"],
                sample_ids=["HG003_sample"],
            ),
            [
                {
                    "alleles": ["T", "C", "G"],
                    "chrom": "chr13",
                    "gene": "BRCA2",
                    "ref": "T",
                    "start": 32315474,
                    "vrs_id": "vrs.67890",
                }
            ],
            1,
            id="patient_ref_and_sample",
        ),
        pytest.param(
            "annotation",
            query_data_types.VariantQuery(
                annotations=[query_data_types.KeyAnnotation(key="gene_symbol")],
            ),
            [
                {
                    "key": "gene_symbol",
                    "val_arr_num": [],
                    "val_arr_str": ["BRCA1", "RNF53"],
                    "vrs_id": "vrs.12345",
                },
                {
                    "key": "gene_symbol",
                    "val_arr_num": [],
                    "val_arr_str": ["ERBB2"],
                    "vrs_id": "vrs.00000",
                },
            ],
            2,
            id="annotation_key_only",
        ),
    ],
)
def test_async_job_api_builder(
    duckdb_connection, monkeypatch, table, query_obj, expected, count
):
    def _duckdb_execute(
        query: str,
        params=None | dict[str, str],
    ):
        duckdb_query = query.replace("default.", '"default".')
        duckdb_query = re.sub(r":([a-z_][a-z0-9_]*)", r"$\1", duckdb_query)
        result = duckdb_connection.execute(duckdb_query, params or {})
        cols = [c[0] for c in result.description]
        rows = result.fetchall()
        result = [dict(zip(cols, row)) for row in rows]
        return json.dumps(result, default=str)

    monkeypatch.setattr(athena_query, "execute_athena_query", _duckdb_execute)
    query, params = query_builder.build_query(query_obj, table, "objects", "duckdb")
    result_json = athena_query.execute_athena_query(query, params)
    actual = json.loads(result_json)
    assert actual == expected

    # Test counts too
    query, params = query_builder.build_query(query_obj, table, "count", "duckdb")
    result_json = athena_query.execute_athena_query(query, params)
    actual = json.loads(result_json)
    assert actual == [{"count": count}]
    # I don't have a speedy way of testing trino queries, but I want to at least
    # make sure the template renders.
    query, params = query_builder.build_query(query_obj, table, "trino")
    assert_valid_trino(query)
    assert query
    assert params


def assert_valid_trino(query: str) -> None:
    """Fail if `query` is not parseable as Trino SQL."""
    try:
        statements = sqlglot.parse(query, read="trino")
    except sqlglot.ParseError as e:
        pytest.fail(f"Invalid Trino query: {e}\n\n{query}")
    assert statements and all(s is not None for s in statements), "Empty query"
