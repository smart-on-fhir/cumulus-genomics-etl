"""Persist sample and MRN aliases received through SQS."""

import json
import logging
import os

from shared import constants, data_types, delta_persist

logger = logging.getLogger()
logger.setLevel("INFO")

persist_path = os.environ.get("PERSIST_PATH")


def lambda_handler(event, context):
    if not persist_path:
        logger.error("No persist path provided in environment variables.")
        return {"statusCode": 500, "message": "No persist path configured."}
    records = event.get("Records", [])
    sample_aliases, mrn_aliases = unmarshall_records(records)
    logger.info(
        "Persisting %d sample aliases and %d MRN aliases",
        len(sample_aliases),
        len(mrn_aliases),
    )

    delta_persist.write_rows_to_delta(
        sample_aliases, persist_path, ["sample_id", "alias"]
    )
    delta_persist.write_rows_to_delta(mrn_aliases, persist_path, ["mrn", "alias"])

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
