import logging

import boto3
import duckdb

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

class SampleDatum:
    sample_id: str
    build: str
    vcf_name: str
    received_time: str
    mrn: str
    athena_id: str

    def __init__(self, sample_id: str, build: str, vcf_name: str, received_time: str, mrn: str):
        self.sample_id = sample_id
        self.build = build
        self.vcf_name = vcf_name
        self.received_time = received_time
        self.mrn = mrn

def pull_sample_data(sample_ids: list[str], build: str, vcf_name: str, sample_info_csv_path: str) -> list[SampleDatum]:
    with duckdb.connect(database=':memory:') as con:
        con.execute(f"CREATE VIEW sample_data AS SELECT * FROM read_csv_auto('{sample_info_csv_path}', all_varchar=1);")
        query: str = '''
            SELECT
                input_list.q_sample_id,
                mrn,
                date_received
            FROM (SELECT unnest(?) AS q_sample_id) AS input_list
            LEFT JOIN 'sample_data' s ON input_list.q_sample_id = s.sample_id
        '''
        logger.info('Executing sample data query...')
        results = con.execute(query, [sample_ids]).fetchall()
        logger.info('Returning mapping results')
        return [SampleDatum(r[0], build, vcf_name, r[2], r[1]) for r in results]

def hydrate_samples(rows: list[SampleDatum]) -> list[dict]:
    return [hydrate_sample(row) for row in rows]

def hydrate_sample(row: SampleDatum) -> dict:
    sample = _create_sample_shell()
    sample['note'] = f'DNA sequencing data from sample ID {row.sample_id} in VCF {row.vcf_name} with build {row.build}'
    sample['subject']['reference'] = row.athena_id
    sample['identifier'][0]['value'] = str(row.sample_id)
    sample['receivedTime'] = row.received_time
    return sample
