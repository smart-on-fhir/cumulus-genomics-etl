from pathlib import Path

import deltalake

from cli import header_cli
from cli.hydrate_sample import sample_query
from shared import constants, data_types, delta_persist


def test_persist_samples(monkeypatch, tmp_path):
    shell = sample_query._create_sample_shell()
    shell["note"] = "I am a note"
    shell["subject"]["reference"] = "0123456789abcdef"
    shell["identifier"][0]["value"] = "B8E2838B-8ECA-3E95-E053-DC90240A9212"
    shell["identifier"][1]["value"] = "0"
    shell["_vcf_id"] = "my_vcf"
    sample = data_types.SampleList([shell])

    delta_persist.write_batch_to_delta(str(tmp_path), sample, "", "my_vcf")
    table_uri = str(tmp_path / sample.table_name())

    after = (
        deltalake.DeltaTable(table_uri)
        .to_pyarrow_table(engine="datafusion")
        .to_pylist()[0]
    )
    assert shell == after


def test_hydrate_deidentify_and_persist_samples(tmp_path):
    """Hydrate samples using example mappings and stage them as local parquet."""
    config_dir = Path("cloud_formation/cloud_config")

    header_cli.run_sample_hydrate(
        sample_ids=[
            data_types.SampleIndexPair(sample_id="my_sample", sample_index=0),
            data_types.SampleIndexPair(sample_id="your_sample", sample_index=1),
        ],
        codebook_json=str(config_dir / "codebook.example.json"),
        mrn_mapping_path=str(config_dir / "mrn_to_sample_id.example.csv"),
        persist_path=str(tmp_path),
        build="GRCh38",
        vcf="foo.bar.vcf.gz",
    )

    actual_rows = (
        deltalake.DeltaTable(tmp_path / f"{constants.GENOMICS_DB_PREFIX}sample")
        .to_pyarrow_table(engine="datafusion")
        .to_pylist()
    )
    assert actual_rows == [
        {
            "resourceType": "Specimen",
            "status": "available",
            "receivedTime": "2020-01-01",
            "note": (
                "DNA sequencing data from sample ID my_sample in VCF "
                "foo.bar.vcf.gz with build GRCh38"
            ),
            "subject": {
                "id": None,
                "display": None,
                "type": None,
                "reference": "7cdb0adea248bce18ee939139d96f4ee7d2f967927b9b79fb78a97b3e5341d36",
            },
            "identifier": [
                {
                    "system": "http://lab-info-system.org/specimens",
                    "value": "my_sample",
                },
                {
                    "system": "http://internal.invalid/vcf-sample-index",
                    "value": "0",
                },
            ],
            "_batch_number": 1,
            "_vcf_id": "foo.bar.vcf.gz",
        },
        {
            "resourceType": "Specimen",
            "status": "available",
            "receivedTime": None,
            "note": (
                "DNA sequencing data from sample ID your_sample in VCF "
                "foo.bar.vcf.gz with build GRCh38"
            ),
            "subject": {
                "id": None,
                "display": None,
                "type": None,
                "reference": "4c52da9fa0428c923260eb37f132e1229c37cccf2f31884c1bd2047e2c757a56",
            },
            "identifier": [
                {
                    "system": "http://lab-info-system.org/specimens",
                    "value": "your_sample",
                },
                {
                    "system": "http://internal.invalid/vcf-sample-index",
                    "value": "1",
                },
            ],
            "_batch_number": 1,
            "_vcf_id": "foo.bar.vcf.gz",
        },
    ]
