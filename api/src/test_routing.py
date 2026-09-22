import pytest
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
