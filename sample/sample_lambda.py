import json
import logging
import os

import boto3
import snowflake.connector
from snowflake.connector.connection import CursorCls

from deidentify import get_athena_codes
from sample_query import hydrate_samples
from sample_persist import persist_samples_to_disk, write_samples_to_s3
from sample_query import pull_sample_data

logger = logging.getLogger()
logger.setLevel("INFO")
key_file = '/tmp/rsa_key.p8'
s3 = boto3.client('s3')

def lambda_handler(event, context):
    destination_bucket = os.environ.get("DESTINATION_BUCKET")
    mapping_csv = os.environ.get("MRN_MAPPING_CSV_PATH")
    mapping_bucket = os.environ.get("MRN_MAPPING_CSV_BUCKET")
    snowflake_secret_uri = os.environ.get('SNOWFLAKE_RSA_KEY')
    valid_env = _validate_env(destination_bucket, mapping_bucket, mapping_csv, snowflake_secret_uri)
    if not valid_env:
        return

    key_file_loc = pull_snowflake_key(snowflake_secret_uri)
    records = event.get('Records', [])
    logger.info(f'Processing {len(records)} records')
    sample_build_vcf_batch: list[tuple[str, str, str]] = []
    body = json.loads(event.get('Records', [])[0]['body'])
    build = body['build']
    vcf = body['vcf']
    batch_num = body['batch_num']
    for sample_id in body['sample_ids']:
        sample_build_vcf_batch.append((sample_id, build, vcf))

    logger.info(f'Downloading mapping CSV')
    local_mapping = pull_mapping_file(mapping_csv, mapping_bucket)
    logger.info(f'Pulling mappings for MRNs')

    logger.info(f'Creating snowflake connection')
    conn = connect_to_snowflake(key_file_loc)
    cur: CursorCls = conn.cursor()
    logger.info('Connection created')
    snowflake_data = pull_sample_data(sample_build_vcf_batch, cur)
    logger.info(f'Pulled data for {len(snowflake_data)} samples')
    logger.info('Pulling athena IDs')
    mrn_mapping = get_athena_codes(local_mapping, [r[2] for r in snowflake_data])
    if None in mrn_mapping.values():
        # let's not put MRNs in logs
        logger.warning(f'One or more MRNs DNE in mapping for vcf {vcf} and batch {batch_num}')
    logger.info(f'Parsed {len(sample_build_vcf_batch)} sample/vcf pairs to hydrate')
    logger.info('Hydrating sample data')
    full_samples = hydrate_samples(snowflake_data, mrn_mapping)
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
