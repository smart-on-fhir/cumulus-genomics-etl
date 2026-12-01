import tempfile
from pathlib import Path

import pyarrow.parquet as pq

from cli import header_cli
from cli.hydrate_sample import sample_query
from shared import constants, data_types, iceberg_persist, pq_persist


def test_persist_samples():
    with tempfile.TemporaryDirectory() as tmp:
        shell = sample_query._create_sample_shell()
        shell["note"] = "I am a note"
        shell["subject"]["reference"] = "0123456789abcdef"
        shell["identifier"][0]["value"] = "B8E2838B-8ECA-3E95-E053-DC90240A9212"
        shell["identifier"][1]["value"] = "0"
        shell["_vcf_id"] = "my_vcf"
        sample = data_types.SampleList([shell])
        db = iceberg_persist.Database("", None, tmp)
        db.write_to_fs_iceberg(sample, "", "my_vcf")
        if db.catalog is None:
            assert False, "Catalog is None, cannot load table"
        table = db.catalog.load_table(f"default.{constants.GENOMICS_DB_PREFIX}sample")
        after = table.scan().to_arrow().to_pylist()[0]
        assert shell == after


def test_hydrate_deidentify_and_persist_samples(monkeypatch, tmp_path):
    """Hydrate samples using example mappings and persist to local parquet."""
    config_dir = Path("cloud_formation/cloud_config")
    monkeypatch.setattr(pq_persist, "root", str(tmp_path))
    monkeypatch.setattr(pq_persist, "uuid_gen", lambda: "test-uuid")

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
        tmp_path / f"{constants.GENOMICS_DB_PREFIX}sample_test-uuid.parquet"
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
