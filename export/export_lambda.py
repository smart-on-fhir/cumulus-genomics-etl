import logging

import boto3
import os
from pathlib import Path

from construct_vcf import (
    create_vcf_headers,
    parse_variant_data,
    parse_annotation_data,
    write_vcf,
)

logger = logging.getLogger()
logger.setLevel("INFO")
s3 = boto3.client("s3")


def lambda_handler(event, context):
    data_root = "./data"
    bucket_name = event.get("bucket_name")
    data_request_name = event.get("data_request_name")
    logger.info("Downloading genomics data...")
    download_genomics_data(bucket_name, data_request_name)
    logger.info("Done downloading data. Constructing VCF...")

    logger.info("Creating VCF headers")
    header_str, samples = create_vcf_headers(data_root)
    logger.info("Parsing variant data")
    variant_data = parse_variant_data(data_root)
    logger.info("Parsing annotations")
    annotation_data = parse_annotation_data("/tmp/athena_data/annotations/")
    logger.info("Writing to VCF...")
    write_vcf(data_root, header_str, variant_data, samples, annotation_data)
    logger.info("Done writing to VCF. Uploading to S3")
    # s3.upload_file(vcf_file_path, bucket_name, f"data_request/{data_request_name}/genomic_data_{data_request_name}.vcf")
    logger.info(f"Done. VCF located at data_request/{data_request_name}")


def download_genomics_data(bucket_name, data_request_name):
    dirs = ["samples", "annotations", "variants", "headers"]

    for directory in dirs:
        # Define the S3 prefix and the local destination
        s3_prefix = f"data_request/{data_request_name}/{directory}/"
        local_dir = Path(f"/tmp/athena_data/{directory}")
        local_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Syncing s3://{bucket_name}/{s3_prefix} to {local_dir}...")

        paginator = s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket_name, Prefix=s3_prefix):
            if "Contents" in page:
                for obj in page["Contents"]:
                    s3_key = obj["Key"]
                    if s3_key.endswith("/"):
                        continue
                    file_name = os.path.basename(s3_key)
                    local_file_path = local_dir / file_name
                    logger.info(f"Pulling {file_name}")
                    s3.download_file(bucket_name, s3_key, str(local_file_path))
                    logger.info(f"  Downloaded: {file_name}")
