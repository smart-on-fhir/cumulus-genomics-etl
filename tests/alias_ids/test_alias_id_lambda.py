import json

import deltalake
import pytest

from alias_ids import alias_id_lambda
from shared import constants


def sqs_event(*messages):
    return {
        "Records": [
            {constants.SQS_MESSAGE_BODY: json.dumps(message)} for message in messages
        ]
    }


def read_table(persist_path, table):
    uri = persist_path / f"{constants.GENOMICS_DB_PREFIX}{table}"
    rows = deltalake.DeltaTable(uri).to_pyarrow_table(engine="datafusion").to_pylist()
    return sorted(rows, key=lambda row: tuple(row.values()))


@pytest.fixture
def persist_path(tmp_path, monkeypatch):
    monkeypatch.setattr(alias_id_lambda, "persist_path", str(tmp_path))
    return tmp_path


def test_does_not_overwrite(persist_path):
    result_a = alias_id_lambda.lambda_handler(
        sqs_event({"sample_id": "sample-1", "alias": "stinky"}), None
    )
    result_b = alias_id_lambda.lambda_handler(
        sqs_event({"sample_id": "sample-1", "alias": "smelly"}), None
    )

    assert result_a == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 0}
    assert result_b == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 0}
    assert read_table(persist_path, "sample_alias") == [
        {"sample_id": "sample-1", "alias": "smelly"},
        {"sample_id": "sample-1", "alias": "stinky"},
    ]


def test_persists_aliases(persist_path):
    event = sqs_event(
        {"sample_id": "sample-1", "alias": "alpha"},
        {"mrn": "mrn-1", "alias": "beta"},
        {"sample_id": "sample-2", "mrn": "mrn-2", "alias": "gamma"},
    )

    result = alias_id_lambda.lambda_handler(event, None)

    assert result == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 2}
    assert read_table(persist_path, "sample_alias") == [
        {"sample_id": "sample-1", "alias": "alpha"},
    ]
    assert read_table(persist_path, "mrn_alias") == [
        {"mrn": "mrn-1", "alias": "beta"},
        {"mrn": "mrn-2", "alias": "gamma"},
    ]


def test_redelivered_messages_are_appended(persist_path):
    event = sqs_event(
        {"sample_id": "sample-1", "alias": "alpha"},
        {"mrn": "mrn-1", "alias": "beta"},
    )

    alias_id_lambda.lambda_handler(event, None)
    alias_id_lambda.lambda_handler(event, None)

    assert read_table(persist_path, "sample_alias") == [
        {"sample_id": "sample-1", "alias": "alpha"},
        {"sample_id": "sample-1", "alias": "alpha"},
    ]
    assert read_table(persist_path, "mrn_alias") == [
        {"mrn": "mrn-1", "alias": "beta"},
        {"mrn": "mrn-1", "alias": "beta"},
    ]


def test_missing_persist_path(monkeypatch):
    monkeypatch.setattr(alias_id_lambda, "persist_path", None)

    result = alias_id_lambda.lambda_handler(sqs_event(), None)

    assert result["statusCode"] == 500


@pytest.mark.parametrize(
    constants.SQS_MESSAGE_BODY,
    [
        {},
        {"sample_id": "sample-1"},
        {"sample_id": "sample-1", "alias": ""},
        {"mrn": None, "alias": "alpha"},
    ],
)
def test_marshall_records_rejects_invalid_messages(body):
    with pytest.raises(ValueError):
        alias_id_lambda.unmarshall_records(
            [{constants.SQS_MESSAGE_BODY: json.dumps(body)}]
        )


def test_unmarshall_records_rejects_empty_sample_id():
    event = sqs_event({"sample_id": "", "alias": "alpha"})

    with pytest.raises(ValueError, match="sample_id must be a non-empty string"):
        alias_id_lambda.unmarshall_records(event["Records"])


def test_unmarshall_records_rejects_missing_sample_id_and_mrn():
    event = sqs_event({"alias": "alpha"})

    with pytest.raises(
        ValueError, match="SQS message body must contain mrn or sample_id"
    ):
        alias_id_lambda.unmarshall_records(event["Records"])


def test_marshall_records_rejects_non_dict_message():
    with pytest.raises(TypeError):
        alias_id_lambda.unmarshall_records(
            [{constants.SQS_MESSAGE_BODY: json.dumps(["not", "a", "dict"])}]
        )
