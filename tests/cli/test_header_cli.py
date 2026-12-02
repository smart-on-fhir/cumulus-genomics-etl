import pathlib

import pyarrow.parquet as pq

from cli import header_cli
from shared import constants


def test_run_parse_headers(tmpdir):
    vcf_path = "tests/data/test_integration.vcf"
    persist_path = pathlib.Path(tmpdir)

    header_cli.run(
        vcf_path=vcf_path,
        persist_path=str(persist_path),
        vcf_build="GRCh38",
        athena_mapping_path="tests/data/fake_mrn_mapping.csv",
        mrn_mapping_path="tests/data/fake_sample_mapping.csv",
    )

    output_path = persist_path / "test_integration"
    parquet_files = {
        path.stem.rsplit("_", 1)[0]: path for path in output_path.glob("*.parquet")
    }

    assert set(parquet_files) == {
        f"{constants.GENOMICS_DB_PREFIX}vcf",
        f"{constants.GENOMICS_DB_PREFIX}annotation_info",
        f"{constants.GENOMICS_DB_PREFIX}sample",
    }

    vcf_rows = pq.read_table(
        parquet_files[f"{constants.GENOMICS_DB_PREFIX}vcf"]
    ).to_pylist()
    assert len(vcf_rows) == 1
    assert vcf_rows[0]["file_name"] == vcf_path
    assert vcf_rows[0]["build"] == "GRCh38"
    assert vcf_rows[0]["sample_ids"] == ["SAMPLE1", "SAMPLE2"]

    annotation_rows = pq.read_table(
        parquet_files[f"{constants.GENOMICS_DB_PREFIX}annotation_info"]
    ).to_pylist()
    assert [row["key"] for row in annotation_rows] == [
        "AF_gnomAD",
        "IntAnn",
        "IHL_VRS",
        "GT",
        "DP",
        "GQ",
        "AD",
        "PL",
    ]
    assert [row["number"] for row in annotation_rows] == [
        "A",
        "1",
        "1",
        "1",
        "1",
        "1",
        "R",
        "G",
    ]

    sample_rows = pq.read_table(
        parquet_files[f"{constants.GENOMICS_DB_PREFIX}sample"]
    ).to_pylist()
    assert sample_rows == [
        {
            "resourceType": "Specimen",
            "status": "available",
            "receivedTime": None,
            "note": (
                "DNA sequencing data from sample ID SAMPLE1 in VCF "
                f"{vcf_path} with build GRCh38"
            ),
            "subject": {
                "id": None,
                "display": None,
                "type": None,
                "reference": "",
            },
            "identifier": [
                {
                    "system": "http://lab-info-system.org/specimens",
                    "value": "SAMPLE1",
                },
                {"system": "http://internal.invalid/vcf-sample-index", "value": "0"},
            ],
            "_batch_number": 1,
            "_vcf_id": vcf_path,
        },
        {
            "resourceType": "Specimen",
            "status": "available",
            "receivedTime": None,
            "note": (
                "DNA sequencing data from sample ID SAMPLE2 in VCF "
                f"{vcf_path} with build GRCh38"
            ),
            "subject": {
                "id": None,
                "display": None,
                "type": None,
                "reference": "",
            },
            "identifier": [
                {
                    "system": "http://lab-info-system.org/specimens",
                    "value": "SAMPLE2",
                },
                {"system": "http://internal.invalid/vcf-sample-index", "value": "1"},
            ],
            "_batch_number": 1,
            "_vcf_id": vcf_path,
        },
    ]
