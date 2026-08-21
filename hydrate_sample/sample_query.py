import logging

import boto3
import duckdb

from shared import data_types

logger = logging.getLogger()
logger.setLevel("INFO")

s3 = boto3.client("s3")


def _create_sample_shell() -> dict:
    return {
        "resourceType": "Specimen",
        "identifier": [{"system": "http://lab-info-system.org/specimens", "value": ""}],
        "status": "available",
        "subject": {
            "id": None,
            "display": None,
            "type": None,
            "reference": "Patient/",
        },
        "receivedTime": "",
        "note": "",
        "_batch_number": 0,
        "_run_id": "",
    }


class SampleDatum:
    sample_id: str
    build: str
    vcf_name: str
    received_time: str
    mrn: str
    athena_id: str

    def __init__(
        self, sample_id: str, build: str, vcf_name: str, received_time: str, mrn: str
    ):
        self.sample_id = sample_id
        self.build = build
        self.vcf_name = vcf_name
        self.received_time = received_time
        self.mrn = mrn


def pull_sample_data(
    sample_ids: list[str], build: str, vcf_name: str, sample_info_csv_path: str
) -> list[SampleDatum]:
    with duckdb.connect(database=":memory:") as con:
        con.execute(
            f"CREATE VIEW sample_data AS SELECT * FROM read_csv_auto('{sample_info_csv_path}', all_varchar=1);"
        )
        query: str = """
            SELECT
                input_list.sample_id,
                mrn,
                date_received
            FROM (SELECT unnest(?) AS sample_id) AS input_list
            LEFT JOIN 'sample_data' s ON input_list.sample_id = s.sample_id
        """
        logger.info("Executing sample data query...")
        results = con.execute(query, [sample_ids]).fetchall()
        logger.info("Returning mapping results")
        return [SampleDatum(r[0], build, vcf_name, r[2], r[1]) for r in results]


def hydrate_samples(rows: list[SampleDatum], batch_num: int) -> data_types.SampleList:
    samples = [hydrate_sample(row, batch_num) for row in rows]
    return data_types.SampleList(samples)


def hydrate_sample(row: SampleDatum, batch_num: int) -> dict:
    sample = _create_sample_shell()
    sample["note"] = (
        f"DNA sequencing data from sample ID {row.sample_id} in VCF {row.vcf_name} with build {row.build}"
    )
    sample["subject"]["reference"] = row.athena_id
    sample["identifier"][0]["value"] = str(row.sample_id)
    sample["receivedTime"] = row.received_time
    sample["_run_id"] = row.vcf_name
    sample["_batch_number"] = batch_num
    return sample
