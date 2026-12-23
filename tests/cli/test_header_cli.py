import pathlib

import deltalake
import pytest

from cli import header_cli
from shared import constants


@pytest.mark.parametrize(
    "vcf_path, index_path, vcf_id, expected_samples",
    [
        (
            "tests/data/test_integration.vcf",
            None,
            None,
            ["SAMPLE1", "SAMPLE2"],
        ),
        (
            "tests/data/test_integration.vcf.gz",
            "tests/data/test_integration.vcf.gz.tbi",
            "original/path/input.vcf.gz",
            ["SAMPLE1", "SAMPLE2"],
        ),
        (
            "tests/data/test_no_sample.vcf",
            None,
            None,
            ["test_no_sample.vcf"],
        ),
    ],
)
def test_run_parse_headers(tmp_path, vcf_path, index_path, vcf_id, expected_samples):
    sample_ids = header_cli.run_parse_headers(
        vcf_path, str(tmp_path), "GRCh38", index_path, vcf_id
    )

    assert sample_ids == expected_samples


def test_run_headers_and_hydrate_samples(tmpdir):
    vcf_path = "tests/data/test_integration.vcf"
    persist_path = pathlib.Path(tmpdir)

    header_cli.run(
        vcf_path=vcf_path,
        persist_path=str(persist_path),
        vcf_build="GRCh38",
        codebook_json="cloud_formation/cloud_config/codebook.example.json",
        mrn_mapping_path="tests/data/fake_sample_mapping.csv",
    )

    table_dirs = {path.name: path for path in persist_path.iterdir() if path.is_dir()}

    assert set(table_dirs) == {
        f"{constants.GENOMICS_DB_PREFIX}vcf",
        f"{constants.GENOMICS_DB_PREFIX}annotation_info",
        f"{constants.GENOMICS_DB_PREFIX}sample",
    }

    def read_rows(table_name):
        return (
            deltalake.DeltaTable(
                table_dirs[f"{constants.GENOMICS_DB_PREFIX}{table_name}"]
            )
            .to_pyarrow_table(engine="datafusion")
            .to_pylist()
        )

    vcf_rows = read_rows("vcf")
    assert len(vcf_rows) == 1
    assert vcf_rows[0]["file_name"] == vcf_path
    assert vcf_rows[0]["build"] == "GRCh38"
    assert vcf_rows[0]["sample_ids"] == ["SAMPLE1", "SAMPLE2"]

    annotation_rows = read_rows("annotation_info")
    assert {row["key"]: row["number"] for row in annotation_rows} == {
        "AF_gnomAD": "A",
        "IntAnn": "1",
        "IHL_VRS": "1",
        "GT": "1",
        "DP": "1",
        "GQ": "1",
        "AD": "R",
        "PL": "G",
    }
    assert len(annotation_rows) == 8

    sample_rows = read_rows("sample")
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
