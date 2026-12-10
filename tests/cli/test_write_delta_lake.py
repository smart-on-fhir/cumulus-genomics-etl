import deltalake

from cli.delta_lake import write_delta_lake
from shared import constants, data_types, delta_persist


def test_write_parquet_to_local_writes_delta_and_clears_staging(tmp_path, monkeypatch):
    staging = tmp_path / "staging"
    persist = tmp_path / "delta"
    monkeypatch.setattr(delta_persist, "root", str(staging))
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", "0/1", [0, 1]))
    delta_persist.write_parquet_to_local(rows, "batch", "foo.vcf.gz")

    write_delta_lake.write_all_tables(
        ["sample_variant"],
        str(staging),
        str(persist),
    )

    table_name = f"{constants.GENOMICS_DB_PREFIX}sample_variant"
    actual = (
        deltalake.DeltaTable(persist / table_name)
        .to_pyarrow_table(engine="datafusion")
        .to_pylist()
    )
    assert actual == [
        {
            "vrs_id": "chr1-1000-A",
            "genotype": "0/1",
            "sample_ids": [0, 1],
            constants.SHARED_COLUMNS_VCF_ID: "foo.vcf.gz",
        }
    ]
    assert not (staging / table_name).exists()


def test_write_parquet_to_local_warns_on_exception(tmp_path, monkeypatch):
    staging = tmp_path / "staging"
    persist = tmp_path / "delta"
    monkeypatch.setattr(delta_persist, "root", str(staging))
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", "0/1", [0, 1]))
    delta_persist.write_parquet_to_local(rows, "batch", "foo.vcf.gz")

    def fail_rmtree(_path):
        raise OSError("Permission denied")

    warnings = []
    monkeypatch.setattr(write_delta_lake.shutil, "rmtree", fail_rmtree)
    monkeypatch.setattr(write_delta_lake.rich_cli, "warn", warnings.append)

    write_delta_lake.write_all_tables(
        ["sample_variant"],
        str(staging),
        str(persist),
    )

    table_name = f"{constants.GENOMICS_DB_PREFIX}sample_variant"
    assert deltalake.DeltaTable.is_deltatable(str(persist / table_name))
    assert (staging / table_name).exists()
    assert len(warnings) == 1
    assert "Permission denied" in warnings[0]


def test_write_parquet_to_local_skips_missing_table(tmp_path):
    persist = tmp_path / "delta"

    write_delta_lake.write_all_tables(
        ["variant"],
        str(tmp_path / "staging"),
        str(persist),
    )

    assert not persist.exists()
