import json
import logging
import os.path

import boto3
import duckdb

s3 = boto3.client('s3')

logger = logging.getLogger()
logger.setLevel("INFO")

def persist_samples_to_disk(rows: list[dict], output_dir: str) -> str:
    if len(rows) == 0:
        logger.info('No rows persisted')
        return

    json_path = os.path.join(output_dir, 'tmp.json')
    parquet_path = os.path.join(output_dir, 'tmp.parquet')
    logger.info(f'Writing parquet file to {output_dir}')
    with open(json_path, 'w') as f_json:
        json.dump(rows, f_json)
    with duckdb.connect(database=':memory:') as con:
        query = f"""
            COPY (SELECT * FROM read_json_auto('{json_path}')) 
            TO '{parquet_path}' 
            (FORMAT PARQUET, COMPRESSION 'ZSTD');
        """
        con.execute(query)
    return parquet_path

def write_samples_to_s3(local_path: str, bucket: str, vcf: str, batch_num: int):
    key = f'sample/{vcf}/{batch_num}.parquet'
    logger.info(f'Writing to s3://{bucket}/{key}')
    s3.upload_file(local_path, bucket, key)