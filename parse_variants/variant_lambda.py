import datetime
import json
import logging
import os

import boto3
import cyvcf2
import parse_variant
from botocore import exceptions

from shared import constants, persist, s3_utils
from vrs_src import vrs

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
    message_body = json.loads(event["Records"][0][constants.SQS_MESSAGE_BODY])
    vcf_file_key = message_body.get(constants.VCF_FILE)
    vcf_file_bucket = message_body.get(constants.VCF_BUCKET)
    index_file_key = message_body.get(constants.VCF_INDEX_FILE)
    range_str = message_body.get(constants.VCF_RANGE)
    vcf_build = message_body.get(constants.VCF_BUILD)
    vrs_id_column = message_body.get(constants.VCF_VRS_COLUMN)
    gene_column = message_body.get(constants.VCF_GENE_COLUMN)
    if (
        vcf_file_key is None
        or vcf_file_bucket is None
        or index_file_key is None
        or range_str is None
    ):
        logger.error("Missing required parameters in message body.")
        return {"statusCode": 400, "message": "Missing required parameters."}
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
        return {"statusCode": 200, constants.SQS_MESSAGE_BODY: "Previously parsed"}
    else:
        logger.info(
            f"variant/{vcf_file_key}_{range_str}_1.parquet DNE, kicking off parsing"
        )
    logger.info(f"Parsing VCF {vcf_file_key} in bucket {vcf_file_bucket}")

    if not vcf_file_key or not vcf_file_bucket or not index_file_key or not range_str:
        logger.info("vcf_file_key or vcf_file_bucket not set")
        return []

    vcf = s3_utils.create_vcf_object(index_file_key, vcf_file_bucket, vcf_file_key, s3)

    logger.info("Creating a temp file for VCF processing")
    tmp_dir = "/tmp/vcf_processing"
    os.makedirs(tmp_dir, exist_ok=True)
    logger.info(
        f"Creating persist.Database object for destination bucket {destination_bucket}"
    )
    db = persist.Database(destination_bucket, s3, tmp_dir)
    process_from_dir(
        vcf_file_key,
        vcf,
        range_str,
        db.write_to_s3,
        vrs_id_column,
        gene_column,
        vcf_build,
    )

    vcf.close()

    return {"statusCode": 200, constants.SQS_MESSAGE_BODY: "Parsed"}


def process_from_dir(
    key: str,
    vcf: cyvcf2.VCF,
    range_str: str,
    persist_fn: persist.PersistFn,
    vrs_id_column: str,
    gene_column: str,
    build: str,
) -> None:
    logger.info("Processing VCF")
    vrs_fn = vrs.pick_vrs_id_function(vcf, vrs_id_column)
    parse_variant.parse_variants(
        key, vcf, range_str, persist_fn, vrs_fn, gene_column, build
    )
    logger.info("Done parsing VCF")


def s3_object_uploaded_within_last_hour(bucket: str, key: str) -> bool:
    logger.info(f"Checking to see if file {key} exists in bucket {bucket}")
    try:
        response = s3.head_object(Bucket=bucket, Key=key)
    except exceptions.ClientError as e:
        if e.response["Error"]["Code"] == "404":
            return False  # object does not exist
        raise  # real error (permissions, etc.)

    last_modified = response["LastModified"]  # timezone-aware datetime
    one_hour_ago = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=1)

    return last_modified >= one_hour_ago
