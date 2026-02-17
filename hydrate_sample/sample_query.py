import logging

import boto3
from snowflake.connector.connection import CursorCls

logger = logging.getLogger()
logger.setLevel("INFO")

s3 = boto3.client('s3')

def _create_sample_shell() -> dict:
    return {
        'resourceType': 'Specimen',
        'identifier': [
            {
                "system": "http://lab-info-system.org/specimens",
                "value": ''
            }
        ],
        "status": "available",
        "subject": {
            "id": None,
            "display": None,
            "type": None,
            "reference": "Patient/",
        },
        "receivedTime": "",
        "note": "",
    }

def pull_sample_data(sample_build_vcf_triplets: list[tuple[str, str, str]], cur: CursorCls) -> list[tuple[str, str, str, str, str]]:
    sample_ids = ','.join([p[0] for p in sample_build_vcf_triplets])
    builds = ','.join([p[1] for p in sample_build_vcf_triplets])
    vcf_names = ','.join([p[2].replace(',', '.') for p in sample_build_vcf_triplets])
    with open('sample_query.sql', 'r') as sql_file:
        logger.info('Constructing query...')
        query = sql_file.read()
        logger.info('Querying snowflake...')
        cur.execute(query, [sample_ids, vcf_names, builds])
        rows = cur.fetchall()
        logger.info(f'{len(rows)} returned.')
        return rows

def hydrate_samples(rows: list[tuple[str, str, str, str, str]], mrn_map: dict) -> list[dict]:
    return [_parse_sample(row, mrn_map[row[2]]) for row in rows]

def _parse_sample(row: tuple[str, str, str, str, str], athena_id: str) -> dict:
    sample = _create_sample_shell()
    sample['note'] = f'DNA sequencing data from sample ID {row[0]} in VCF {row[1]} with build {row[4]}'
    sample['subject']['reference'] = athena_id
    sample['identifier'][0]['value'] = str(row[0])
    if row[3] != 'UNKNOWN':
        sample['receivedTime'] = row[3]
    else:
        del sample['receivedTime']
    return sample
