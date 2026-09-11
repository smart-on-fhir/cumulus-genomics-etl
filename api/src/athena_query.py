import datetime
import json
import logging
import os
import uuid

import awswrangler as wr
import boto3

database = os.environ.get("GLUE_DATABASE")
output_s3_location = os.environ.get("OUTPUT_S3_LOCATION")
workgroup = os.environ.get("WORKGROUP")
region = os.environ.get("AWS_REGION", "us-east-1")

logger = logging.getLogger()
logger.setLevel("INFO")

boto3_session = boto3.Session(region_name=region)


class EnvironmentVariableError(Exception):
    pass


def execute_athena_query(
    query: str,
    params: dict[str, str] | None = None,
) -> str:
    if not database:
        raise EnvironmentVariableError("GLUE_DATABASE environment variable is not set")
    if not output_s3_location:
        raise EnvironmentVariableError(
            "OUTPUT_S3_LOCATION environment variable is not set"
        )
    if not workgroup:
        raise EnvironmentVariableError("WORKGROUP environment variable is not set")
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


def _json_type_check(obj):
    if isinstance(obj, datetime.datetime | datetime.date):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if hasattr(obj, "item"):  # numpy scalar types (int64, float64, Timestamp, etc.)
        return obj.item()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
