import pytest

from api.src import variant_api

EMPTY = variant_api.VariantFilter([], [], [], [], [], {}, [], [])


@pytest.mark.parametrize(
    "event, expected_params, function_name",
    [
        (
            {
                "resource": "/sample/{sample_id}",
                "path": "/sample/SAMPLE-1",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"sample_id": "SAMPLE-1"},
            },
            variant_api.RequestParams(None, None, None, "SAMPLE-1", [], EMPTY, 0, 10),
            "query_sample",
        ),
        (
            {
                "resource": "/variant/{vrs_id}/{sample_id}",
                "path": "/sample/vrs_id_123/SAMPLE-1",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"sample_id": "SAMPLE-1", "vrs_id": "vrs_id_123"},
            },
            variant_api.RequestParams(
                None, None, "vrs_id_123", "SAMPLE-1", [], EMPTY, 0, 10
            ),
            "query_sample_variant",
        ),
        (
            {
                "resource": "/annotation/{annotation_key}",
                "path": "/annotation/IHL_GENE",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"annotation_key": "IHL_GENE"},
            },
            variant_api.RequestParams(None, "IHL_GENE", None, None, [], EMPTY, 0, 10),
            "query_annotation_info",
        ),
        (
            {
                "resource": "/annotation/{annotation_key}/{vrs_id}",
                "path": "/annotation/IHL_GENE",
                "httpMethod": "POST",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"annotation_key": "IHL_GENE", "vrs_id": "vrs_id.1"},
                "body": '{"some_filter": "value"}',
            },
            variant_api.RequestParams(
                None, "IHL_GENE", "vrs_id.1", None, [], EMPTY, 0, 10
            ),
            "query_annotation",
        ),
        (
            {
                "resource": "/variant/{vrs_id}",
                "path": "/variant/vrs_id_123",
                "httpMethod": "GET",
                "multiValueHeaders": None,
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"vrs_id": "vrs_id_123"},
            },
            variant_api.RequestParams(None, None, "vrs_id_123", None, [], EMPTY, 0, 10),
            "query_variant",
        ),
        (
            {
                "resource": "/vcf/{vcf_id}",
                "path": "/vcf/my_vcf",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {"vcf_id": "my_vcf"},
            },
            variant_api.RequestParams("my_vcf", None, None, None, [], EMPTY, 0, 10),
            "query_vcf",
        ),
        (
            {
                "resource": "/narnia",
                "path": "/narnia",
                "httpMethod": "GET",
                "queryStringParameters": None,
                "multiValueQueryStringParameters": None,
                "pathParameters": {},
            },
            variant_api.RequestParams(None, None, None, None, [], EMPTY, 0, 10),
            None,
        ),
    ],
)
def test_route_resolution(event, expected_params, function_name):
    request_params, fn = variant_api.parse_params(event)

    if fn is None:
        assert fn == function_name
    else:
        assert fn.__code__.co_qualname == function_name
    assert request_params == expected_params
