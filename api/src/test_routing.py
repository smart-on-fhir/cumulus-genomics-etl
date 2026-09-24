import pytest
import request_utils
import routing


@pytest.mark.parametrize(
    "status, expected_code",
    [
        ("NOT_FOUND", 404),
        ("SUCCEEDED", 200),
        ("FAILED", 500),
        ("CANCELLED", 500),
        ("QUEUED", 202),
        ("RUNNING", 202),
        ("SPAGHETTI", 500),
    ],
)
def test_handle_result_request(monkeypatch, status: str, expected_code: int):
    result_fn = lambda _: (None, status)
    monkeypatch.setattr(routing.async_job_api, "get_query_result", result_fn)
    response = routing.handle_result_request({})
    assert expected_code == response["statusCode"]


def test_lambda_handler_bad_query(monkeypatch):
    target_method = "/query/sample"

    class ExplodingEx(Exception):
        pass

    def exploding_query(_):
        raise ExplodingEx("Oh no")

    mock_handlers = {target_method: exploding_query}
    monkeypatch.setattr(routing, "QUERY_HANDLERS", mock_handlers)
    event = {
        "resource": target_method,
        "body": "{}",
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 500,
        "body": '{"error": "Oh no"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_query(monkeypatch):
    target_method = "/query/sample"
    mock_handlers = {target_method: lambda _: "{}"}
    monkeypatch.setattr(routing, "QUERY_HANDLERS", mock_handlers)
    event = {
        "resource": target_method,
        "body": "{}",
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 200,
        "body": "{}",
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_no_query():
    event = {
        "resource": "/query/snample",
        "body": "{}",
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 400,
        "body": '{"message": "Invalid request params"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_bad_json():
    event = {
        "resource": "/query/sample",
        "body": ":)",
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 400,
        "body": '{"error": "1 validation error for VariantQuery\\n  Invalid JSON: expected value at line 1 column 1 [type=json_invalid, input_value=\':)\', input_type=str]\\n    For further information visit https://errors.pydantic.dev/2.13/v/json_invalid"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected
