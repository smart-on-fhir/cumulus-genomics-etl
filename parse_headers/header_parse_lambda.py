import json
import logging

import boto3


s3 = boto3.client("s3", use_ssl=False)
sqs = boto3.client("sqs")

logger = logging.getLogger()
logger.setLevel("INFO")


def lambda_handler(event, context):
    logger.info(":)")
    return {
        "status_code": 200,
        "message": "This is a placeholder.",
    }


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
