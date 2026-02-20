import json
import logging
import os

import boto3

from deidentify import populate_athena_codes
from sample_query import hydrate_samples, SampleDatum, pull_sample_data
from sample_persist import persist_samples_to_disk, write_samples_to_s3

logger = logging.getLogger()
logger.setLevel("INFO")
key_file = '/tmp/rsa_key.p8'
s3 = boto3.client('s3')

def lambda_handler(event, context):
    destination_bucket = os.environ.get("DESTINATION_BUCKET")
    athena_mapping_key = os.environ.get("ATHENA_MAPPING_CSV_PATH")
    mrn_mapping_key = os.environ.get("MRN_MAPPING_CSV_PATH")
    mapping_bucket = os.environ.get("MAPPING_BUCKET")
    valid_env = _validate_env(destination_bucket, mapping_bucket, athena_mapping_key, mrn_mapping_key)
    if not valid_env:
        return

    records = event.get('Records', [])
    logger.info(f'Processing {len(records)} records')
    body = json.loads(event.get('Records', [])[0]['body'])
    build = body['build']
    vcf = body['vcf']
    batch_num = body['batch_num']
    sample_ids: list[str] = body['sample_ids']

    logger.info(f'Downloading athena mapping CSV')
    local_athena_mapping = pull_mapping_file(athena_mapping_key, mapping_bucket)
    logger.info(f'Downloading sample info CSV')
    local_sample_info = pull_mapping_file(mrn_mapping_key, mapping_bucket)
    sample_data: list[SampleDatum] = pull_sample_data(sample_ids, local_sample_info)
    logger.info(f'Pulled data for {len(sample_data)} samples')
    logger.info('Pulling athena IDs')
    mrn_mapping = populate_athena_codes(local_athena_mapping, sample_data)
    if None in mrn_mapping.values():
        # let's not put MRNs in logs
        logger.warning(f'One or more MRNs DNE in mapping for vcf {vcf} and batch {batch_num}')
    logger.info(f'Parsed {len(sample_ids)} sample/vcf pairs to hydrate')
    logger.info('Hydrating sample data')
    full_samples = hydrate_samples(sample_data)
    logger.info('Writing samples to local parquet')
    local_parquet = persist_samples_to_disk(full_samples, '/tmp/')
    logger.info(f'Persisting samples to {destination_bucket}')
    write_samples_to_s3(local_parquet, destination_bucket, body['vcf'], batch_num)


def _validate_env(bucket: str | None, mapping_bucket: str | None, mapping_csv: str | None, key_loc: str | None) -> bool:
    if bucket is None:
        logger.info('No bucket set, exiting')
        return False
    elif mapping_csv is None:
        logger.warning('No mapping csv location set, exiting')
        return False
    elif mapping_bucket is None:
        logger.warning('No mapping bucket set, exiting')
        return False
    elif key_loc is None:
        logger.warning('No snowflake secret set, exiting')
        return False
    else:
        logger.info(f'Destination bucket: {bucket}')
        logger.info(f'Using CSV at s3://{mapping_bucket}/{mapping_csv} to deidentify MRNs')
        return True


def pull_snowflake_key(secret_name: str) -> str:
    session = boto3.session.Session()
    client = session.client(service_name='secretsmanager', region_name="us-east-1")
    response = client.get_secret_value(SecretId=secret_name)
    logger.info('Successfully pulled snowflake secret')
    secret_key = response['SecretString']
    with open(key_file, 'w') as k:
        k.write(secret_key)
        return key_file


def connect_to_snowflake(key_file_loc):
    account = 'ita05443.us-east-1'
    host = 'ita05443.us-east-1.snowflakecomputing.com'
    user = 'SVC_IRBP00000159_RA'
    warehouse = 'RESEARCH_COMPUTING_WH'
    database = 'I2B2_PROD'
    schema = 'EDW'
    role = 'ra_i2b2_protocol_role'

    return snowflake.connector.connect(
        host=host,
        user=user,
        private_key_file=key_file_loc,
        account=account,
        warehouse=warehouse,
        database=database,
        schema=schema,
        role=role,
        port=443
    )

def pull_mapping_file(s3_path: str, bucket: str) -> str:
    local_path = "/tmp/mapping.csv.gz"
    s3.download_file(bucket, s3_path, local_path)
    return local_path
