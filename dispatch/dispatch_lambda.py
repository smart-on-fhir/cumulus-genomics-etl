import json
import logging
import os

import boto3
import cyvcf2
import file_chunker

from shared import constants

s3 = boto3.client("s3", use_ssl=False)
sqs = boto3.client("sqs")

logger = logging.getLogger()
logger.setLevel("INFO")


def _async_dispatch_parse(
    key: str,
    bucket: str,
    range_str: str,
    queue_url: str,
    vcf_build: str,
    vrs_id_column: str,
    gene_column: str,
):
    logger.info(
        f"Dispatching a parsing job to queue {queue_url} for range {range_str}..."
    )
    body = {
        constants.VCF_BUCKET: bucket,
        constants.VCF_FILE: key,
        constants.VCF_INDEX_FILE: key + ".tbi",
        constants.VCF_RANGE: range_str,
        constants.VCF_BUILD: vcf_build,
        constants.VCF_VRS_COLUMN: vrs_id_column,
        constants.VCF_GENE_COLUMN: gene_column,
    }
    sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(body))


def lambda_handler(event, context):
    vcf_build = event.get(constants.VCF_BUILD, "GRCh38")
    vrs_id_column = event.get(constants.VCF_VRS_COLUMN, constants.UNKNOWN)
    if vrs_id_column == constants.UNKNOWN:
        logger.warning(
            "vrs_id_column not provided in event. Parsing will be significantly slower."
        )
    gene_column = event.get(constants.VCF_GENE_COLUMN, constants.UNKNOWN)
    if gene_column == constants.UNKNOWN:
        logger.warning(
            "gene_column not provided in event. Gene based queries will not work."
        )
    source_key = event.get("source_key")
    source_bucket = event.get("source_bucket")
    header_queue_url = os.environ.get("VCF_HEADER_QUEUE_URL")
    segment_queue_url = os.environ.get("VCF_SEGMENT_QUEUE_URL")
    chunk_size_mb = int(os.environ.get("CHUNK_SIZE_MB", "25"))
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
        f"Starting chunking into {chunk_size_mb} MB chunks and dispatching. Key = {source_key} Bucket = {source_bucket}"
    )
    logger.info("Downloading tbi...")
    local_tbi = "/tmp/file.vcf.gz.tbi"
    s3.download_file(source_bucket, source_key + ".tbi", local_tbi)
    logger.info("Generating presigned URL")
    vcf_url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": source_bucket, "Key": source_key},
        ExpiresIn=3600,
    )
    vcf_url = vcf_url.replace("https://", "http://")
    logger.info("Constructing VCF")
    vcf = cyvcf2.VCF(vcf_url)
    vcf.set_index(local_tbi)
    logger.info("Calculating size of VCF...")
    vcf_size_bytes = float(
        s3.head_object(Bucket=source_bucket, Key=source_key)["ContentLength"]
    )
    chunk_size_bytes = chunk_size_mb * 1024 * 1024
    logger.info(f"VCF is {vcf_size_bytes} bytes (compressed). Creating ranges")
    ranges = file_chunker.create_chunk_ranges(vcf_size_bytes, vcf, chunk_size_bytes)
    logger.info(f"Calculated {len(ranges)} ranges for this VCF. Dispatching...")
    for r in ranges:
        _async_dispatch_parse(
            source_key,
            source_bucket,
            r,
            segment_queue_url,
            vcf_build,
            vrs_id_column,
            gene_column,
        )
    logger.info("Dispatching header parsing job...")
    _async_dispatch_parse(
        source_key,
        source_bucket,
        "header",
        header_queue_url,
        vcf_build,
        vrs_id_column,
        gene_column,
    )
    return {
        "status_code": 200,
        "message": ranges,
    }
