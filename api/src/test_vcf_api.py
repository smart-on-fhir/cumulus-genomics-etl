import pytest
import vcf_api

EMPTY = vcf_api.VariantFilter([], [], [], [], [], {}, [], [])


@pytest.mark.parametrize(
    "event, expected_params, function_name",
    [
        (
            {
                "resource": "/{cohort_id}/vcf/sample/{sample_id}",
                "path": "/my_cohort/sample/SAMPLE-1",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"sample_id": "SAMPLE-1", "cohort_id": "my_cohort"},
            },
            vcf_api.RequestParams(
                None, None, None, "SAMPLE-1", [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_sample",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/variant/{vrs_id}/{sample_id}",
                "path": "/my_cohort/sample/vrs_id_123/SAMPLE-1",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {
                    "sample_id": "SAMPLE-1",
                    "vrs_id": "vrs_id_123",
                    "cohort_id": "my_cohort",
                },
            },
            vcf_api.RequestParams(
                None, None, "vrs_id_123", "SAMPLE-1", [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_sample_variant",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/annotation/{annotation_key}",
                "path": "/my_cohort/annotation/IHL_GENE",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {
                    "annotation_key": "IHL_GENE",
                    "cohort_id": "my_cohort",
                },
            },
            vcf_api.RequestParams(
                None, "IHL_GENE", None, None, [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_annotation_info",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/annotation/{annotation_key}/{vrs_id}",
                "path": "/my_cohort/annotation/IHL_GENE",
                "httpMethod": "POST",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {
                    "annotation_key": "IHL_GENE",
                    "vrs_id": "vrs_id.1",
                    "cohort_id": "my_cohort",
                },
                "body": '{"some_filter": "value"}',
            },
            vcf_api.RequestParams(
                None, "IHL_GENE", "vrs_id.1", None, [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_annotation",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/variant/{vrs_id}",
                "path": "/my_cohort/variant/vrs_id_123",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"vrs_id": "vrs_id_123", "cohort_id": "my_cohort"},
            },
            vcf_api.RequestParams(
                None, None, "vrs_id_123", None, [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_variant",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/vcf/{vcf_id}",
                "path": "/my_cohort/vcf/my_vcf",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"vcf_id": "my_vcf", "cohort_id": "my_cohort"},
            },
            vcf_api.RequestParams(
                "my_vcf", None, None, None, [], EMPTY, 0, 10, "my_cohort"
            ),
            "query_vcf",
        ),
        (
            {
                "resource": "/{cohort_id}/vcf/narnia",
                "path": "/my_cohort/narnia",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"cohort_id": "my_cohort"},
            },
            vcf_api.RequestParams(
                None, None, None, None, [], EMPTY, 0, 10, "my_cohort"
            ),
            None,
        ),
    ],
)
def test_route_resolution(event, expected_params, function_name):
    request_params, fn = vcf_api.parse_params(event)

    if fn is None:
        assert fn == function_name
    else:
        assert fn.__code__.co_qualname == function_name
    assert request_params == expected_params
