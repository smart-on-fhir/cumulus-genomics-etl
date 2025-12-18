import json
import logging
import os

import boto3

from parse_vcf import process_vcf, batch_process_vcf
from persist import Database

s3 = boto3.client('s3')

logger = logging.getLogger()
logger.setLevel("INFO")

def fix_dict(samples: list[dict]):
    for s in samples:
        s['received_time'] = json.dumps(s['received_time'], default=str)
    return samples

def lambda_handler(event, context):
    vcf_file_key = event.get('vcf_file_key')
    vcf_file_bucket= event.get('vcf_file_bucket')

    logger.info(f'Parsing VCF {vcf_file_key} in bucket {vcf_file_bucket}')

    if not vcf_file_key or not vcf_file_bucket:
        logging.info('vcf_file_key or vcf_file_bukcet not set')
        return []

    logging.info('Creating a temp file for VCF processing')
    tmp_dir = '/tmp/vcf_processing'
    os.makedirs(tmp_dir, exist_ok=True)
    vcf_processing_path = os.path.join(tmp_dir, 'input.vcf')
    try:
        # Download VCF
        s3.download_file(vcf_file_bucket, vcf_file_key, vcf_processing_path)
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

    bucket = os.environ.get("DESTINATION_BUCKET")
    batch_size = int(os.environ.get("BATCH_SIZE"))
    logging.info(f'Creating Database object for destination bucket {bucket}')
    db = Database(bucket, s3, tmp_dir)
    return process_from_dir(vcf_processing_path, batch_size, db.write_to_s3)


def process_from_dir(vcf_processing_path: str, size: int, persist_fn) -> list[dict]:
    logging.info(f'Processing VCF {vcf_processing_path}')
    samples = batch_process_vcf(vcf_processing_path, size, persist_fn)
    logging.info('Done parsing VCF')
    return fix_dict([s.dict() for s in samples])
