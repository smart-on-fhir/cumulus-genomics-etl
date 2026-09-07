import json
import logging
import os

import boto3
import deidentify
import sample_query

from shared import constants, pq_persist

logger = logging.getLogger()
logger.setLevel("INFO")
key_file = "/tmp/rsa_key.p8"
s3 = boto3.client("s3")


def lambda_handler(event, context):
    destination_bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")
    # CSV of mrn, anon_id
    athena_mapping_key = os.environ.get("ATHENA_MAPPING_CSV_PATH")
    # CSV of sample_id, mrn, date_received
    mrn_mapping_key = os.environ.get("MRN_MAPPING_CSV_PATH")
    mapping_bucket = os.environ.get("MAPPING_BUCKET")
    if (
        not destination_bucket
        or not athena_mapping_key
        or not mrn_mapping_key
        or not mapping_bucket
    ):
        logger.warning("One or more required environment variables not set, exiting")
        return
    else:
        logger.info(f"Destination bucket: {destination_bucket}")
        logger.info(
            f"Using CSV at s3://{mapping_bucket}/{athena_mapping_key} to deidentify MRNs"
        )
        logger.info(f"Using CSV at s3://{mapping_bucket}/{mrn_mapping_key} find MRNs")

    records = event.get("Records", [])
    logger.info(f"Processing {len(records)} records")
    body = json.loads(event.get("Records", [])[0][constants.SQS_MESSAGE_BODY])
    build = body["build"]
    vcf = body["vcf"]
    batch_num = body["batch_num"]
    sample_ids: list[str] = body["sample_ids"]

    logger.info(f"Downloading athena mapping CSV {athena_mapping_key}")
    local_athena_mapping = pull_mapping_file(athena_mapping_key, mapping_bucket)
    logger.info(f"Downloading sample info CSV {mrn_mapping_key}")
    local_sample_info = pull_mapping_file(mrn_mapping_key, mapping_bucket)
    sample_data: list[sample_query.SampleDatum] = sample_query.pull_sample_data(
        sample_ids, build, vcf, local_sample_info
    )
    logger.info(f"Pulled data for {len(sample_data)} samples")
    logger.info("Pulling athena IDs")
    sample_data = deidentify.populate_athena_codes(local_athena_mapping, sample_data)
    if None in [s.mrn for s in sample_data]:
        # let's not put MRNs in logs
        logger.warning(
            f"One or more MRNs DNE in mapping for vcf {vcf} and batch {batch_num}"
        )
    logger.info(f"Parsed {len(sample_ids)} sample/vcf pairs to hydrate")
    logger.info("Hydrating sample data")
    full_samples = sample_query.hydrate_samples(sample_data, batch_num)
    pq_persist.write_to_s3_pq(full_samples, vcf, "sample")
    logger.info("Writing samples to local parquet")


def pull_mapping_file(s3_path: str, bucket: str) -> str:
    # The two mappings are downloaded during a single invocation.  Keep their
    # local copies separate so the second download cannot overwrite the first.
    local_path = os.path.join("/tmp", os.path.basename(s3_path))
    s3.download_file(bucket, s3_path, local_path)
    return local_path
