import datetime
import json
import logging
import os
import typing
import uuid

import awswrangler as wr
import boto3
from botocore import exceptions

database = os.environ.get("GLUE_DATABASE")
output_s3_location = os.environ.get("OUTPUT_S3_LOCATION")
workgroup = os.environ.get("WORKGROUP")
region = os.environ.get("AWS_REGION", "us-east-1")

logger = logging.getLogger()
logger.setLevel("INFO")

boto3_session = boto3.Session(region_name=region)

query_status = typing.Literal[
    "QUEUED", "RUNNING", "FAILED", "CANCELLED", "SUCCEEDED", "NOT_FOUND"
]


class EnvironmentVariableError(Exception):
    pass


def retrieve_athena_results(query_execution_id: str) -> tuple[str, query_status]:
    status = get_query_status(query_execution_id)
    match status:
        case "NOT_FOUND":
            return json.dumps({"reason": "Query not found"}), status
        case "QUEUED" | "RUNNING":
            return json.dumps({"reason": "Query still running"}), status
        case "FAILED" | "CANCELLED":
            return json.dumps({"reason": "Query failed or canceled"}), status
        case "SUCCEEDED":
            df = wr.athena.get_query_results(query_execution_id=query_execution_id)
            result = df.to_dict(orient="records")
            return json.dumps(result, default=_json_type_check), status


def get_query_status(query_execution_id: str) -> query_status:
    try:
        execution_info = wr.athena.get_query_execution(
            query_execution_id=query_execution_id
        )
        return execution_info["Status"]["State"]
    except exceptions.ClientError as e:
        if e.response["Error"]["Code"] == "InvalidRequestException":
            return "NOT_FOUND"
        raise


def post_athena_query(
    query: str,
    params: dict[str, str] | None = None,
) -> str:
    print(query)
    print(params)
    verify_env()
    return wr.athena.start_query_execution(
        sql=query,
        params=params,
        database=database,
        s3_output=output_s3_location,
        wait=False,
    )


def execute_athena_query(
    query: str,
    params: dict[str, str] | None = None,
) -> str:
    verify_env()
    logger.info(f"{output_s3_location=} {workgroup=} {database=}")
    df = wr.athena.read_sql_query(
        sql=query,
        database=database,
        s3_output=output_s3_location,
        workgroup=workgroup,
        params=params,
        boto3_session=boto3_session,
        data_source="AwsDataCatalog",
        ctas_approach=False,
    )
    result = df.to_dict(orient="records")
    return json.dumps(result, default=_json_type_check)


def verify_env():
    if not database:
        raise EnvironmentVariableError("GLUE_DATABASE environment variable is not set")
    if not output_s3_location:
        raise EnvironmentVariableError(
            "OUTPUT_S3_LOCATION environment variable is not set"
        )
    if not workgroup:
        raise EnvironmentVariableError("WORKGROUP environment variable is not set")


def _json_type_check(obj):
    if isinstance(obj, datetime.datetime | datetime.date):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if hasattr(obj, "item"):  # numpy scalar types (int64, float64, Timestamp, etc.)
        return obj.item()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
