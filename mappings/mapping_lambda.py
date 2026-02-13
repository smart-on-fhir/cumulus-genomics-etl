import logging
import os

import boto3
import snowflake.connector
from snowflake.connector.connection import CursorCls

from sample_id_to_mrn import update_sample_id_mapping

logger = logging.getLogger()
logger.setLevel("INFO")
key_file = '/tmp/rsa_key.p8'
s3 = boto3.client('s3')


def lambda_handler(event, context):
    mapping_s3_key = os.environ.get("MRN_MAPPING_CSV_PATH")
    mapping_s3_bucket = os.environ.get("MRN_MAPPING_CSV_BUCKET")
    snowflake_secret_uri = os.environ.get('SNOWFLAKE_RSA_KEY')
    if not mapping_s3_key:
        logger.info('MRN_MAPPING_CSV_PATH not set. Exiting')
        return
    if not mapping_s3_bucket:
        logger.info('MRN_MAPPING_CSV_BUCKET not set. Exiting')
        return
    if not snowflake_secret_uri:
        logger.info('SNOWFLAKE_RSA_KEY not set. Exiting')
        return
    logger.info('Env seems correctly configured. Connecting to snowflake')
    key_file_loc = pull_snowflake_key(snowflake_secret_uri)
    logger.info('Pulled snowflake secret')
    conn = connect_to_snowflake(key_file_loc)
    cur: CursorCls = conn.cursor()
    logger.info('Connection created and cursor created')
    local_mapping = '/tmp/sample_mapping.csv'
    update_sample_id_mapping(local_mapping, cur)
    logger.info('Pushing mapping to s3')
    upload_from_local(local_mapping, mapping_s3_key, mapping_s3_bucket)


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

def upload_from_local(local_mapping: str, s3_path: str, bucket: str):
    try:
        s3.upload_file(local_mapping, bucket, s3_path)
    except Exception as e:
        logger.error(e)