from pathlib import Path

import deltalake
import pyarrow.parquet as pq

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
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))

    delta_persist.write_parquet_to_local(sample, "", "my_vcf")
    table_uri = str(tmp_path / "delta" / sample.table_name())
    delta_persist.write_parquet_to_delta(
        tmp_path / sample.table_name(),
        table_uri,
        "my_vcf",
        sample.clear_table_fields(),
    )

    after = deltalake.DeltaTable(table_uri).to_pyarrow_table().to_pylist()[0]
    assert shell == after


def test_hydrate_deidentify_and_persist_samples(monkeypatch, tmp_path):
    """Hydrate samples using example mappings and stage them as local parquet."""
    config_dir = Path("cloud_formation/cloud_config")
    # run_sample_hydrate sets the root itself; patching restores it after the test
    monkeypatch.setattr(delta_persist, "root", str(tmp_path))

    header_cli.run_sample_hydrate(
        sample_ids=[
            data_types.SampleIndexPair(sample_id="my_sample", sample_index=0),
            data_types.SampleIndexPair(sample_id="your_sample", sample_index=1),
        ],
        athena_mapping_path=str(config_dir / "mrn_to_anon_id.example.csv"),
        mrn_mapping_path=str(config_dir / "mrn_to_sample_id.example.csv"),
        persist_path=str(tmp_path),
        build="GRCh38",
        vcf="foo.bar.vcf.gz",
    )

    actual_rows = pq.read_table(
        tmp_path / f"{constants.GENOMICS_DB_PREFIX}sample"
    ).to_pylist()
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
                "reference": "foo_anon_id_foo",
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
                "reference": "bar_anon_id_bar",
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
