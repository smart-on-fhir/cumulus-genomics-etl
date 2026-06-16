import json
import logging
import os
from datetime import datetime, timezone, timedelta

import boto3
from botocore.exceptions import ClientError
from cyvcf2 import VCF

from parse_vcf import batch_process_vcf
from persist import Database, PersistFn

s3 = boto3.client("s3", use_ssl=False)
sqs = boto3.client("sqs")
lambda_client = boto3.client("lambda")

logger = logging.getLogger()
logger.setLevel("INFO")


def fix_dict(samples: list[dict]):
    for s in samples:
        s["received_time"] = json.dumps(s["received_time"], default=str)
    return samples


def lambda_handler(event, context):
    message_body = json.loads(event["Records"][0]["body"])
    vcf_file_key = message_body.get("vcf_file_key")
    vcf_file_bucket = message_body.get("vcf_file_bucket")
    index_file_key = message_body.get("index_file_key")
    range_str = message_body.get("range")
    if (
        vcf_file_key is None
        or vcf_file_bucket is None
        or index_file_key is None
        or range_str is None
    ):
        logger.error("Missing required parameters in message body.")
        return {"statusCode": 400, "message": "Missing required parameters."}
    persist_header_data: bool = bool(message_body.get("persist_header_data", False))
    force_overwrite: bool = bool(message_body.get("force_overwrite", False))
    destination_bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    if not destination_bucket:
        logger.error("No destination bucket provided in environment variables.")
        return {"statusCode": 500, "message": "No destination bucket configured."}

    already_processed = s3_object_uploaded_within_last_hour(
        destination_bucket, f"variant/{vcf_file_key}_{range_str}_1.parquet"
    ) or s3_object_uploaded_within_last_hour(
        destination_bucket, f"variant/{vcf_file_key}_{range_str}_0.parquet"
    )
    if already_processed and not force_overwrite:
        logger.info("Duplicate call detected (fresh parquets). Short circuiting")
        return {"statusCode": 200, "body": "Previously parsed"}
    else:
        logger.info(
            f"variant/{vcf_file_key}_{range_str}_1.parquet DNE, kicking off parsing"
        )
    logger.info(f"Parsing VCF {vcf_file_key} in bucket {vcf_file_bucket}")

    if not vcf_file_key or not vcf_file_bucket or not index_file_key or not range_str:
        logging.info("vcf_file_key or vcf_file_bucket not set")
        return []

    vcf = create_vcf_object(index_file_key, vcf_file_bucket, vcf_file_key)

    logging.info("Creating a temp file for VCF processing")
    tmp_dir = "/tmp/vcf_processing"
    os.makedirs(tmp_dir, exist_ok=True)
    logging.info(
        f"Creating Database object for destination bucket {destination_bucket}"
    )
    db = Database(destination_bucket, s3, tmp_dir)
    process_from_dir(vcf_file_key, vcf, range_str, db.write_to_s3, persist_header_data)

    return {"statusCode": 200, "body": "Parsed"}


def create_vcf_object(index_file_key, vcf_file_bucket, vcf_file_key) -> VCF:
    logging.info("Downloading tbi...")
    local_tbi = "/tmp/file.vcf.gz.tbi"
    s3.download_file(vcf_file_bucket, index_file_key, local_tbi)
    logging.info("Generating presigned URL")
    vcf_url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": vcf_file_bucket, "Key": vcf_file_key},
        ExpiresIn=3600,
    )
    vcf_url = vcf_url.replace("https://", "http://")
    logging.info("Constructing VCF")
    vcf = VCF(vcf_url)
    vcf.set_index(local_tbi)
    return vcf


def process_from_dir(
    key: str,
    vcf: VCF,
    range_str: str,
    persist_fn: PersistFn,
    persist_header_data: bool,
) -> None:
    logging.info("Processing VCF")
    batch_process_vcf(key, vcf, range_str, persist_fn, persist_header_data)
    logging.info("Done parsing VCF")


def s3_object_uploaded_within_last_hour(bucket: str, key: str) -> bool:
    logger.info(f"Checking to see if file {key} exists in bucket {bucket}")
    try:
        response = s3.head_object(Bucket=bucket, Key=key)
    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            return False  # object does not exist
        raise  # real error (permissions, etc.)

    last_modified = response["LastModified"]  # timezone-aware datetime
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)

    return last_modified >= one_hour_ago
