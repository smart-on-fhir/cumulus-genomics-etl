import json
import logging
import os

import boto3

from parse_headers import parse_header
from shared import constants, data_types, pq_persist, rich_cli, s3_utils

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
    message_body = json.loads(event["Records"][0][constants.SQS_MESSAGE_BODY])
    vcf_file_key = message_body.get(constants.VCF_FILE)
    vcf_file_bucket = message_body.get(constants.VCF_BUCKET)
    index_file_key = message_body.get(constants.VCF_INDEX_FILE)
    vcf_build = message_body.get(constants.VCF_BUILD)
    if vcf_file_key is None or vcf_file_bucket is None or index_file_key is None:
        logger.error("Missing required parameters in message body.")
        return {"statusCode": 400, "message": "Missing required parameters."}

    destination_bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    sample_queue = os.environ.get("VCF_SAMPLE_QUEUE_URL")
    if not destination_bucket:
        logger.error("No destination bucket provided in environment variables.")
        return {"statusCode": 500, "message": "No destination bucket configured."}
    if not sample_queue:
        logger.error("No sample queue provided.")
        return {"statusCode": 500, "message": "No sample queue provided."}

    rich_cli.info(f"Parsing {vcf_file_key=} in {vcf_file_bucket=}")

    vcf = s3_utils.create_vcf_object(index_file_key, vcf_file_bucket, vcf_file_key, s3)

    rich_cli.info("Creating a temp file for VCF processing")
    tmp_dir = "/tmp/vcf_processing"
    os.makedirs(tmp_dir, exist_ok=True)
    rich_cli.info(f"Creating Database object {destination_bucket=}")
    samples = parse_header.parse_vcf_headers(
        vcf_file_key, vcf, pq_persist.write_to_s3_pq, vcf_build
    )
    vcf.close()
    sample_ids = [
        [data_types.SampleIndexPair(s.sample_id, i) for s in samples[i : i + 50]]
        for i in range(0, len(samples), 50)
    ]
    for i, batch in enumerate(sample_ids):
        _async_dispatch_hydrate_samples(
            sample_queue, i, batch, vcf_build, samples[0].vcf
        )
    return {"statusCode": 200, "message": "Good."}


def _async_dispatch_hydrate_samples(
    queue_url: str,
    batch_num: int,
    samples: list[data_types.SampleIndexPair],
    build: str,
    vcf: str,
):
    rich_cli.info(
        f"Dispatching a parsing job {queue_url=} for sample: {batch_num=} {vcf=}..."
    )
    body = data_types.SampleBatch(build, vcf, batch_num, samples)
    sqs.send_message(QueueUrl=queue_url, MessageBody=body.model_dump_json())
