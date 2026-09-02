"""Persist sample and MRN aliases received through SQS."""

import json
import logging
import os

import boto3

from shared import constants, data_types, iceberg_persist

logger = logging.getLogger()
logger.setLevel("INFO")
s3 = boto3.client("s3")

destination_bucket = os.environ.get("ATHENA_OUTPUT_BUCKET", "NO_BUCKET")
local_destination = os.environ.get("LOCAL_OUTPUT_DIR", "NO_DIR")
database = iceberg_persist.Database(destination_bucket, s3, local_destination)


def lambda_handler(event, context):
    if destination_bucket == "NO_BUCKET" and local_destination == "NO_DIR":
        logger.error(
            "No destination bucket or local destination provided in environment variables."
        )
        return {"statusCode": 500, "message": "No destination bucket configured."}
    records = event.get("Records", [])
    sample_aliases, mrn_aliases = unmarshall_records(records)
    logger.info(
        "Persisting %d sample aliases and %d MRN aliases",
        len(sample_aliases),
        len(mrn_aliases),
    )

    if destination_bucket == "NO_BUCKET":
        database.write_to_fs_iceberg(sample_aliases, "", "")
        database.write_to_fs_iceberg(mrn_aliases, "", "")
    else:
        database.write_to_s3_iceberg(sample_aliases, "", "")
        database.write_to_s3_iceberg(mrn_aliases, "", "")

    return {
        "statusCode": 200,
        "sample_aliases": len(sample_aliases),
        "mrn_aliases": len(mrn_aliases),
    }


def unmarshall_records(
    records: list[dict],
) -> tuple[data_types.SampleAliasList, data_types.MrnAliasList]:
    sample_aliases = data_types.SampleAliasList()
    mrn_aliases = data_types.MrnAliasList()

    for record in records:
        message = json.loads(record[constants.SQS_MESSAGE_BODY])
        if not isinstance(message, dict):
            raise TypeError("SQS message body must be a JSON object")

        alias = message.get("alias")
        if not isinstance(alias, str) or not alias:
            raise ValueError("SQS message body must contain a non-empty string alias")

        if "mrn" in message:
            mrn = message["mrn"]
            if not isinstance(mrn, str) or not mrn:
                raise ValueError("mrn must be a non-empty string")
            mrn_aliases.add_row((mrn, alias))
        elif "sample_id" in message:
            sample_id = message["sample_id"]
            if not isinstance(sample_id, str) or not sample_id:
                raise ValueError("sample_id must be a non-empty string")
            sample_aliases.add_row((sample_id, alias))
        else:
            raise ValueError("SQS message body must contain mrn or sample_id")

    return sample_aliases, mrn_aliases
