import datetime
import json
import uuid
from unittest.mock import Mock

import athena_query
import numpy as np
import pytest
from botocore.exceptions import ClientError


@pytest.mark.parametrize(
    "value, expected",
    [
        (datetime.date(2024, 2, 3), "2024-02-03"),
        (
            datetime.datetime(2024, 2, 3, 4, 5, 6, tzinfo=datetime.UTC),
            "2024-02-03T04:05:06+00:00",
        ),
        (
            uuid.UUID("12345678-1234-5678-1234-567812345678"),
            "12345678-1234-5678-1234-567812345678",
        ),
        (np.int64(42), 42),
        (np.float64(1.5), 1.5),
    ],
)
def test_json_type_check_supported_values(value, expected):
    result = athena_query._json_type_check(value)
    assert result == expected
    assert type(result) is type(expected)


def test_json_type_check_rejects_unsupported_value():
    with pytest.raises(TypeError, match="is not JSON serializable"):
        athena_query._json_type_check(object())


@pytest.mark.parametrize(
    "location, workgroup, missing",
    [
        (None, "primary", "OUTPUT_S3_LOCATION"),
        ("", "primary", "OUTPUT_S3_LOCATION"),
        ("s3://results/", "", "WORKGROUP"),
        ("s3://results/", None, "WORKGROUP"),
        (None, None, "OUTPUT_S3_LOCATION"),
    ],
)
def test_verify_env_missing_variables(monkeypatch, location, workgroup, missing):
    monkeypatch.setattr(athena_query, "output_s3_location", location)
    monkeypatch.setattr(athena_query, "workgroup", workgroup)
    with pytest.raises(athena_query.EnvironmentVariableError, match=missing):
        athena_query.verify_env()


def test_verify_env_with_required_variables(monkeypatch):
    monkeypatch.setattr(athena_query, "output_s3_location", "s3://results/")
    monkeypatch.setattr(athena_query, "workgroup", "primary")
    assert athena_query.verify_env() is None


@pytest.mark.parametrize(
    "status, reason",
    [
        ("NOT_FOUND", "Query not found"),
        ("QUEUED", "Query still running"),
        ("RUNNING", "Query still running"),
        ("FAILED", "Query failed or canceled"),
        ("CANCELLED", "Query failed or canceled"),
    ],
)
def test_retrieve_athena_results_incomplete(monkeypatch, status, reason):
    get_status = Mock(return_value=status)
    get_results = Mock()
    monkeypatch.setattr(athena_query, "get_query_status", get_status)
    monkeypatch.setattr(athena_query.wr.athena, "get_query_results", get_results)

    result, returned_status = athena_query.retrieve_athena_results("query-id")

    assert json.loads(result) == {"reason": reason}
    assert returned_status == status
    get_status.assert_called_once_with("query-id")
    get_results.assert_not_called()


def test_retrieve_athena_results_succeeded(monkeypatch):
    records = [{"date": datetime.date(2024, 2, 3), "count": np.int64(2)}]
    dataframe = Mock()
    dataframe.to_dict.return_value = records
    get_status = Mock(return_value="SUCCEEDED")
    get_results = Mock(return_value=dataframe)
    monkeypatch.setattr(athena_query, "get_query_status", get_status)
    monkeypatch.setattr(athena_query.wr.athena, "get_query_results", get_results)

    result, status = athena_query.retrieve_athena_results("query-id")

    assert json.loads(result) == [{"date": "2024-02-03", "count": 2}]
    assert status == "SUCCEEDED"
    get_status.assert_called_once_with("query-id")
    get_results.assert_called_once_with(query_execution_id="query-id")
    dataframe.to_dict.assert_called_once_with(orient="records")


def test_get_query_status(monkeypatch):
    get_execution = Mock(return_value={"Status": {"State": "SUCCEEDED"}})
    monkeypatch.setattr(athena_query.wr.athena, "get_query_execution", get_execution)

    assert athena_query.get_query_status("query-id") == "SUCCEEDED"
    get_execution.assert_called_once_with(query_execution_id="query-id")


@pytest.mark.parametrize("code", ["InvalidRequestException", "AccessDeniedException"])
def test_get_query_status_client_errors(monkeypatch, code):
    error = ClientError(
        {"Error": {"Code": code, "Message": "error"}}, "GetQueryExecution"
    )
    monkeypatch.setattr(
        athena_query.wr.athena, "get_query_execution", Mock(side_effect=error)
    )

    if code == "InvalidRequestException":
        assert athena_query.get_query_status("query-id") == "NOT_FOUND"
    else:
        with pytest.raises(ClientError) as exc_info:
            athena_query.get_query_status("query-id")
        assert exc_info.value is error
