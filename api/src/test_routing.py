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
    target_method = "/{cohort_id}/query/sample"

    class ExplodingEx(Exception):
        pass

    def exploding_query(_):
        raise ExplodingEx("Oh no")

    mock_handlers = {target_method: exploding_query}
    monkeypatch.setattr(routing, "QUERY_HANDLERS", mock_handlers)
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["my_cohort"])
    event = {
        "resource": target_method,
        "body": "{}",
        "pathParameters": {"cohort_id": "my_cohort"},
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 500,
        "body": '{"error": "Oh no"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_query(monkeypatch):
    target_method = "/{cohort_id}/query/sample"
    mock_handlers = {target_method: lambda _: "{}"}
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["my_cohort"])
    monkeypatch.setattr(routing, "QUERY_HANDLERS", mock_handlers)
    event = {
        "resource": target_method,
        "body": "{}",
        "pathParameters": {"cohort_id": "my_cohort"},
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 200,
        "body": "{}",
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_no_query(monkeypatch):
    event = {
        "resource": "/{cohort_id}/query/snample",
        "body": "{}",
        "pathParameters": {"cohort_id": "my_cohort"},
    }
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["my_cohort"])

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 400,
        "body": '{"message": "Invalid request params"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_not_query_or_vcf(monkeypatch):
    event = {
        "resource": "/{cohort_id}/complicated/",
        "body": "{}",
        "pathParameters": {"cohort_id": "my_cohort"},
    }
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["my_cohort"])

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 404,
        "body": '{"error": "Weird route: /{cohort_id}/complicated/"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_bad_json(monkeypatch):
    event = {
        "resource": "/{cohort_id}/query/sample",
        "body": ":)",
        "pathParameters": {"cohort_id": "my_cohort"},
    }
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["my_cohort"])

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 400,
        "body": '{"error": "Expecting value: line 1 column 1 (char 0)"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_no_cohort():
    event = {
        "resource": "/query/sample",
        "body": "{}",
        "pathParameters": {},
    }

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 400,
        "body": '{"error": "No cohort :("}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected


def test_lambda_handler_invalid_cohort(monkeypatch):
    event = {
        "resource": "/{cohort_id}/query/sample",
        "body": "{}",
        "pathParameters": {"cohort_id": "my_cohort"},
    }
    monkeypatch.setattr(routing, "ALLOWED_COHORTS", ["some_other_cohort"])

    actual = routing.lambda_handler(event, None)
    expected = {
        "statusCode": 403,
        "body": '{"error": "Cohort not permitted"}',
        "headers": request_utils.CORS_HEADERS,
    }
    assert actual == expected
