import io
import logging
import os
import re
import urllib.parse

import boto3
import pyarrow.parquet as pq

from shared import data_types, iceberg_persist

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")


def process_object(
    db: iceberg_persist.Database, bucket: str, key: str, warehouse: str, namespace: str
) -> None:
    logger.info(
        f"Processing object {key} for warehouse={warehouse}, namespace={namespace}"
    )

    # determine which table
    table_regex = r"(^staging/)([a-z_]+)/(\d+.parquet$)"
    match = re.search(table_regex, key)
    if match:
        table_name = match.group(2)
    else:
        logger.error("Cannot parse parquet")
        return
    table_meta = data_types.from_table_name(table_name)
    iceberg = db.init_s3_iceberg_table(
        table_meta.table_name(), table_meta.schema(), table_meta.partition_spec()
    )
    obj = s3.get_object(Bucket=bucket, Key=key)
    logger.info(f"Appending to table {table_name}")
    arrow_table = pq.read_table(io.BytesIO(obj["Body"].read()))
    iceberg.append(arrow_table)
    logger.info("Done appending to table")


def delete_s3_object(bucket: str, key: str) -> None:
    """Delete an object from S3.

    :param bucket: S3 bucket name
    :param key: S3 object key
    """
    logger.info(f"Deleting object s3://{bucket}/{key}...")
    s3.delete_object(Bucket=bucket, Key=key)
    logger.info(f"Successfully deleted object s3://{bucket}/{key}")


def lambda_handler(event: dict, context) -> dict:
    """AWS Lambda handler consuming S3 ObjectCreated events.

    Extracts the bucket and key for each created object, executes processing logic,
    and deletes the object upon completion.
    """
    athena_genomics_warehouse = os.environ.get("ATHENA_GENOMICS_WAREHOUSE")
    athena_genomics_namespace = os.environ.get("ATHENA_GENOMICS_NAMESPACE")

    if not athena_genomics_warehouse:
        logger.error("ATHENA_GENOMICS_WAREHOUSE environment variable is not set.")
        return {
            "statusCode": 500,
            "message": "Missing ATHENA_GENOMICS_WAREHOUSE environment variable.",
        }

    if not athena_genomics_namespace:
        logger.error("ATHENA_GENOMICS_NAMESPACE environment variable is not set.")
        return {
            "statusCode": 500,
            "message": "Missing ATHENA_GENOMICS_NAMESPACE environment variable.",
        }

    records = event.get("Records", [])
    if not records:
        logger.warning("No records found in event.")
        return {"statusCode": 200, "message": "No records to process."}

    db = iceberg_persist.Database(
        records[0].get("s3", {}).get("bucket", {}).get("name"), s3, "/tmp/"
    )

    processed_count = 0
    for record in records:
        s3_info = record.get("s3", {})
        bucket_name = s3_info.get("bucket", {}).get("name")
        raw_key = s3_info.get("object", {}).get("key")

        if not bucket_name or not raw_key:
            logger.warning(f"Skipping record due to missing bucket or key: {record}")
            continue

        key = urllib.parse.unquote_plus(raw_key)
        logger.info(
            f"Received S3 ObjectCreated event for bucket: {bucket_name}, key: {key}"
        )

        process_object(
            db=db,
            bucket=bucket_name,
            key=key,
            warehouse=athena_genomics_warehouse,
            namespace=athena_genomics_namespace,
        )

        delete_s3_object(bucket=bucket_name, key=key)
        processed_count += 1

    return {
        "statusCode": 200,
        "processed_count": processed_count,
    }
