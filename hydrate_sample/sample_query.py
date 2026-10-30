import dataclasses
import logging

import boto3
import duckdb

from shared import data_types, rich_cli

logger = logging.getLogger()
logger.setLevel("INFO")

s3 = boto3.client("s3")


def _create_sample_shell() -> dict:
    return {
        "resourceType": "Specimen",
        "identifier": [
            {"system": "http://lab-info-system.org/specimens", "value": ""},
            {"system": "http://internal.invalid/vcf-sample-index", "value": ""},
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
        "_batch_number": 0,
        "_vcf_id": "",
    }


@dataclasses.dataclass
class SampleDatum:
    sample_index: int
    sample_id: str
    build: str
    vcf_name: str
    received_time: str
    mrn: str
    athena_id: str | None


def pull_sample_data(
    sample_ids: list[data_types.SampleIndexPair],
    build: str,
    vcf_name: str,
    sample_info_csv_path: str,
) -> list[SampleDatum]:
    with duckdb.connect(database=":memory:") as con:
        con.execute(
            f"CREATE VIEW sample_data AS SELECT * FROM read_csv_auto('{sample_info_csv_path}', all_varchar=1);"
        )
        query: str = """
            SELECT
                input_list.sample_id,
                input_list.sample_index,
                mrn,
                date_received
            FROM (SELECT unnest(?, recursive := true)) AS input_list
            LEFT JOIN 'sample_data' s ON input_list.sample_id = s.sample_id
        """
        rich_cli.debug("Executing sample data query...")
        results = con.execute(query, [[s.model_dump() for s in sample_ids]]).fetchall()
        rich_cli.debug("Returning mapping results")
        return [
            SampleDatum(
                sample_index=r[1],
                sample_id=r[0],
                build=build,
                vcf_name=vcf_name,
                received_time=r[3],
                mrn=r[2],
                athena_id=None,
            )
            for r in results
        ]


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
    sample["identifier"][1]["value"] = str(row.sample_index)
    sample["receivedTime"] = row.received_time
    sample["_vcf_id"] = row.vcf_name
    sample["_batch_number"] = batch_num
    return sample
