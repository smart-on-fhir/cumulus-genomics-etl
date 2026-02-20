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
    queue_url = os.environ.get("VCF_CHUNK_QUEUE_URL")
    message_body = json.loads(event["Records"][0]["body"])
    vcf_file_key = message_body.get("vcf_file_key")
    vcf_file_bucket = message_body.get("vcf_file_bucket")
    index_file_key = message_body.get("index_file_key")
    range_str = message_body.get("range")
    persist_header_data: bool = bool(message_body.get("persist_header_data", False))
    force_overwrite: bool = bool(message_body.get("force_overwrite", False))
    bucket = os.environ.get("DESTINATION_BUCKET")

    already_processed = s3_object_uploaded_within_last_hour(
        bucket, f"variant/{vcf_file_key}_{range_str}_1.parquet"
    ) or s3_object_uploaded_within_last_hour(
        bucket, f"variant/{vcf_file_key}_{range_str}_0.parquet"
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
    logging.info(f"Creating Database object for destination bucket {bucket}")
    db = Database(bucket, s3, tmp_dir)
    process_from_dir(
        vcf_file_key, vcf, range_str, db.write_to_s3, persist_header_data, queue_url
    )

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
    queue_url: str,
) -> None:
    logging.info("Processing VCF")
    samples = batch_process_vcf(key, vcf, range_str, persist_fn, persist_header_data)
    if samples:
        logger.info(f"Dispatching {len(samples)} samples to hydration queue")
    _async_dispatch_hydrate(key, samples, queue_url)
    logging.info("Done parsing VCF")


def _async_dispatch_hydrate(
    vcf_name: str, samples: list[tuple[str, str]], queue_url: str
):
    batches = []
    for i in range(0, len(samples), 100):
        batches.append(
            {
                "sample_ids": [s[0] for s in samples[i : i + 100]],
                "build": samples[0][1],
                "batch_num": i,
                "vcf": vcf_name,
            }
        )
    logger.info(f"Created {len(batches)} batches of samples to be hydrated")
    for batch in batches:
        sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(batch))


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
