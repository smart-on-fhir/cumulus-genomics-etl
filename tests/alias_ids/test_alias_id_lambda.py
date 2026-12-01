import json
from unittest import mock

import boto3
import moto
import pytest
from moto.moto_server import threaded_moto_server
from pyiceberg.catalog import glue

from alias_ids import alias_id_lambda
from shared import constants, iceberg_persist

MOTO_SERVER_IP = "127.0.0.1"
MOTO_SERVER_PORT = 5001
server = threaded_moto_server.ThreadedMotoServer(
    ip_address=MOTO_SERVER_IP, port=MOTO_SERVER_PORT
)
server.start()


def test_does_not_overwrite():
    event_a = {
        "Records": [
            {
                constants.SQS_MESSAGE_BODY: json.dumps(
                    {"sample_id": "sample-1", "alias": "stinky"}
                )
            }
        ]
    }
    event_b = {
        "Records": [
            {
                constants.SQS_MESSAGE_BODY: json.dumps(
                    {"sample_id": "sample-1", "alias": "smelly"}
                )
            }
        ]
    }
    with moto.mock_aws():
        s3 = boto3.client(
            "s3",
            region_name="us-east-1",
            endpoint_url=f"http://{MOTO_SERVER_IP}:{MOTO_SERVER_PORT}",
        )
        s3.create_bucket(Bucket="fake_bucket")
        db = iceberg_persist.Database("fake_bucket", s3, "/tmp/")
        db.catalog = glue.GlueCatalog(
            "test_catalog",
            warehouse="s3://fake_bucket/warehouse",
            **{
                "s3.endpoint": f"http://{MOTO_SERVER_IP}:{MOTO_SERVER_PORT}",
                "s3.region": "us-east-1",
                "s3.asynchronous": "false",
                "py-io-impl": "pyiceberg.io.pyarrow.PyArrowFileIO",
            },
        )
        db.catalog.create_namespace_if_not_exists("default")
        alias_id_lambda.database = db
        alias_id_lambda.destination_bucket = "fake_bucket"
        result_a = alias_id_lambda.lambda_handler(event_a, None)
        result_b = alias_id_lambda.lambda_handler(event_b, None)

        table = db.catalog.load_table(
            f"default.{constants.GENOMICS_DB_PREFIX}sample_alias"
        )
        actual_rows = table.scan().to_arrow().to_pylist()
    assert result_a == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 0}
    assert result_b == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 0}
    assert actual_rows == [
        {"sample_id": "sample-1", "alias": "smelly"},
        {"sample_id": "sample-1", "alias": "stinky"},
    ]


def test_persists_aliases():
    event = {
        "Records": [
            {
                constants.SQS_MESSAGE_BODY: json.dumps(
                    {"sample_id": "sample-1", "alias": "alpha"}
                )
            },
            {constants.SQS_MESSAGE_BODY: json.dumps({"mrn": "mrn-1", "alias": "beta"})},
            {
                constants.SQS_MESSAGE_BODY: json.dumps(
                    {"sample_id": "sample-2", "mrn": "mrn-2", "alias": "gamma"}
                )
            },
        ]
    }

    alias_id_lambda.database = mock.Mock()
    alias_id_lambda.destination_bucket = "narnia"
    result = alias_id_lambda.lambda_handler(event, None)

    assert result == {"statusCode": 200, "sample_aliases": 1, "mrn_aliases": 2}
    sample_aliases, mrn_aliases = [
        call.args[0]
        for call in alias_id_lambda.database.write_to_s3_iceberg.call_args_list
    ]
    assert sample_aliases.to_tuple("unused", "unused") == (["sample-1"], ["alpha"])
    assert mrn_aliases.to_tuple("unused", "unused") == (
        ["mrn-1", "mrn-2"],
        ["beta", "gamma"],
    )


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


def test_marshall_records_rejects_non_dict_message():
    with pytest.raises(TypeError):
        alias_id_lambda.unmarshall_records(
            [{constants.SQS_MESSAGE_BODY: json.dumps(["not", "a", "dict"])}]
        )
