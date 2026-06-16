import os

import json
import logging

import boto3

from file_chunker import create_chunk_ranges
from cyvcf2 import VCF

s3 = boto3.client("s3", use_ssl=False)
sqs = boto3.client("sqs")

logger = logging.getLogger()
logger.setLevel("INFO")


def _async_dispatch_parse(
    key: str, bucket: str, range_str: str, queue_url: str, persist_header_data: bool
):
    logger.info(
        f"Dispatching a parsing job to queue {queue_url} for range {range_str}..."
    )
    body = {
        "vcf_file_bucket": bucket,
        "vcf_file_key": key,
        "index_file_key": key + ".tbi",
        "range": range_str,
        "persist_header_data": persist_header_data,
    }
    sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(body))


def lambda_handler(event, context):
    source_key = event.get("source_key")
    source_bucket = event.get("source_bucket")
    header_queue_url = os.environ.get("VCF_HEADER_QUEUE_URL")
    segment_queue_url = os.environ.get("VCF_SEGMENT_QUEUE_URL")
    if not source_key:
        logger.error("No source key provided in event.")
        return {"status_code": 400, "message": "No source key provided."}
    if not source_bucket:
        logger.error("No source bucket provided in event.")
        return {"status_code": 400, "message": "No source bucket provided."}
    if not header_queue_url:
        logger.error("No header queue URL provided in environment variables.")
        return {"status_code": 500, "message": "No header queue URL configured."}
    if not segment_queue_url:
        logger.error("No segment queue URL provided in environment variables.")
        return {"status_code": 500, "message": "No segment queue URL configured."}

    logger.info(
        f"Starting chunking and dispatch. Key = {source_key} Bucket = {source_bucket}"
    )
    logging.info("Downloading tbi...")
    local_tbi = "/tmp/file.vcf.gz.tbi"
    s3.download_file(source_bucket, source_key + ".tbi", local_tbi)
    logging.info("Generating presigned URL")
    vcf_url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": source_bucket, "Key": source_key},
        ExpiresIn=3600,
    )
    vcf_url = vcf_url.replace("https://", "http://")
    logging.info("Constructing VCF")
    vcf = VCF(vcf_url)
    vcf.set_index(local_tbi)
    logging.info("Calculating size of VCF...")
    vcf_size_bytes = float(
        s3.head_object(Bucket=source_bucket, Key=source_key)["ContentLength"]
    )
    one_hundred_mb = 100_000_000
    logging.info(f"VCF is {vcf_size_bytes} bytes (compressed). Creating ranges")
    ranges = create_chunk_ranges(vcf_size_bytes, vcf, one_hundred_mb)
    logger.info(f"Calculated {len(ranges)} ranges for this VCF. Dispatching...")
    for i, r in enumerate(ranges):
        _async_dispatch_parse(source_key, source_bucket, r, segment_queue_url, i == 0)
    logger.info("Dispatching header parsing job...")
    _async_dispatch_parse(source_key, source_bucket, "header", header_queue_url, True)
    return {
        "status_code": 200,
        "message": ranges,
    }
