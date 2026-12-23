from unittest.mock import Mock

import pytest
from async_job import async_job_api, query_data_types


@pytest.mark.parametrize(
    "handler, kwargs",
    [
        (async_job_api.post_sample_query, {"table": "sample"}),
        (async_job_api.post_variant_query, {"table": "variant"}),
        (async_job_api.post_annotation_query, {"table": "annotation"}),
        (
            async_job_api.post_sample_count_query,
            {"table": "sample", "query_type": "count"},
        ),
        (
            async_job_api.post_variant_count_query,
            {"table": "variant", "query_type": "count"},
        ),
        (
            async_job_api.post_annotation_count_query,
            {"table": "annotation", "query_type": "count"},
        ),
    ],
)
def test_post_query_calls_builder_and_athena(monkeypatch, handler, kwargs):
    query = query_data_types.VariantQuery(cohort_id="my_cohort", genes=["BRCA1"])
    params = {"gene": "BRCA1"}
    build_query = Mock(return_value=("SELECT ...", params))
    post_query = Mock(return_value="execution-id")
    monkeypatch.setattr(async_job_api.query_builder, "build_query", build_query)
    monkeypatch.setattr(async_job_api.athena_query, "post_athena_query", post_query)

    assert handler(query) == "execution-id"

    build_query.assert_called_once_with(query, **kwargs)
    post_query.assert_called_once_with("my_cohort", "SELECT ...", params)
