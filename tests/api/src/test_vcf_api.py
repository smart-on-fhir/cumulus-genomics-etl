import json
from unittest.mock import Mock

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


def test_run_request_dispatches_query(monkeypatch):
    query = Mock(return_value='[{"id": "SAMPLE-1"}]')
    monkeypatch.setattr(vcf_api, "query_sample", query)
    event = {
        "resource": "/{cohort_id}/vcf/sample/{sample_id}",
        "pathParameters": {"cohort_id": "my_cohort", "sample_id": "SAMPLE-1"},
    }

    assert vcf_api.run_request(event) == ('[{"id": "SAMPLE-1"}]', 200)
    query.assert_called_once_with(
        vcf_api.RequestParams(
            None, None, None, "SAMPLE-1", [], EMPTY, 0, 10, "my_cohort"
        )
    )


def test_run_request_invalid_route():
    event = {"resource": "/unknown", "pathParameters": {"cohort_id": "my_cohort"}}

    body, status = vcf_api.run_request(event)

    assert status == 400
    assert json.loads(body) == {"message": "Invalid request params"}


def test_lambda_handler_options_does_not_run_query(monkeypatch):
    run_request = Mock()
    monkeypatch.setattr(vcf_api, "run_request", run_request)

    response = vcf_api.lambda_handler({"httpMethod": "OPTIONS"}, None)

    assert response == vcf_api.request_utils.format_response_body("", 200)
    run_request.assert_not_called()


@pytest.mark.parametrize(
    "resource, expected_body, expected_status",
    [
        ("/{cohort_id}/vcf/sample/{sample_id}", '[{"id": "SAMPLE-1"}]', 200),
        ("/unknown", '{"message": "Invalid request params"}', 400),
    ],
)
def test_lambda_handler_formats_request_result(
    monkeypatch, resource, expected_body, expected_status
):
    query = Mock(return_value='[{"id": "SAMPLE-1"}]')
    monkeypatch.setattr(vcf_api, "query_sample", query)
    event = {
        "httpMethod": "GET",
        "resource": resource,
        "pathParameters": {"cohort_id": "my_cohort", "sample_id": "SAMPLE-1"},
    }

    response = vcf_api.lambda_handler(event, None)

    assert response == vcf_api.request_utils.format_response_body(
        expected_body, expected_status
    )
    assert query.call_count == (1 if expected_status == 200 else 0)


def test_lambda_handler_formats_exception(monkeypatch):
    query = Mock(side_effect=RuntimeError("Athena unavailable"))
    monkeypatch.setattr(vcf_api, "query_sample", query)
    event = {
        "httpMethod": "GET",
        "resource": "/{cohort_id}/vcf/sample/{sample_id}",
        "pathParameters": {"cohort_id": "my_cohort", "sample_id": "SAMPLE-1"},
    }

    response = vcf_api.lambda_handler(event, None)

    assert response == vcf_api.request_utils.format_response_body(
        {"error": "Athena unavailable"}, 500
    )
    query.assert_called_once()
