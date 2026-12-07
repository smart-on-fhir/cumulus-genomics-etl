import deltalake

from cli.delta_lake import upload_delta_lake
from shared import constants, data_types, delta_persist


def test_commit_table_writes_delta_and_clears_staging(tmp_path, monkeypatch):
    staging = tmp_path / "staging"
    persist = tmp_path / "delta"
    monkeypatch.setattr(delta_persist, "root", str(staging))
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", "0/1", [0, 1]))
    delta_persist.write_parquet_to_local(rows, "batch", "foo.vcf.gz")

    upload_delta_lake.upload_all_tables(
        ["sample_variant"], str(staging), str(persist), "foo.vcf.gz"
    )

    table_name = f"{constants.GENOMICS_DB_PREFIX}sample_variant"
    actual = deltalake.DeltaTable(persist / table_name).to_pyarrow_table().to_pylist()
    assert actual == [
        {
            "vrs_id": "chr1-1000-A",
            "genotype": "0/1",
            "sample_ids": [0, 1],
            constants.SHARED_COLUMNS_VCF_ID: "foo.vcf.gz",
        }
    ]
    assert not (staging / table_name).exists()


def test_commit_table_skips_missing_staging(tmp_path):
    persist = tmp_path / "delta"

    upload_delta_lake.upload_all_tables(
        ["variant"], str(tmp_path / "staging"), str(persist), "foo.vcf.gz"
    )

    assert not persist.exists()
