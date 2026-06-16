import json
import logging
import os

import boto3

from parse_headers.parse_header import parse_vcf_headers
from shared import persist
from shared.s3_utils import create_vcf_object

s3 = boto3.client("s3", use_ssl=False)
sqs = boto3.client("sqs")
lambda_client = boto3.client("lambda")

logger = logging.getLogger()
logger.setLevel("INFO")


def fix_dict(samples: list[dict]) -> list[dict]:
    for s in samples:
        s["received_time"] = json.dumps(s["received_time"], default=str)
    return samples


def lambda_handler(event, context):
    message_body = json.loads(event["Records"][0]["body"])
    vcf_file_key = message_body.get("vcf_file_key")
    vcf_file_bucket = message_body.get("vcf_file_bucket")
    index_file_key = message_body.get("index_file_key")
    if vcf_file_key is None or vcf_file_bucket is None or index_file_key is None:
        logger.error("Missing required parameters in message body.")
        return {"statusCode": 400, "message": "Missing required parameters."}

    destination_bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    if not destination_bucket:
        logger.error("No destination bucket provided in environment variables.")
        return {"statusCode": 500, "message": "No destination bucket configured."}

    logger.info(f"Parsing VCF {vcf_file_key} in bucket {vcf_file_bucket}")

    vcf = create_vcf_object(index_file_key, vcf_file_bucket, vcf_file_key, s3)

    logging.info("Creating a temp file for VCF processing")
    tmp_dir = "/tmp/vcf_processing"
    os.makedirs(tmp_dir, exist_ok=True)
    logging.info(
        f"Creating Database object for destination bucket {destination_bucket}"
    )
    db = persist.Database(destination_bucket, s3, tmp_dir)
    parse_vcf_headers(vcf_file_key, vcf, db.write_to_s3)

    return {"statusCode": 200, "body": "Parsed"}
