import deltalake

from cli.delta_lake import write_delta_lake
from shared import constants, data_types, delta_persist


def test_compact_all_tables_compacts_batches(tmp_path, monkeypatch):
    persist = tmp_path / "delta"
    monkeypatch.setattr(delta_persist, "root", str(persist))
    rows = data_types.SampleVariantList()
    rows.add_row(("chr1-1000-A", "0/1", [0, 1]))
    for batch in ["chr1:1:2", "chr1:3:4"]:
        delta_persist.write_batch_to_delta(rows, batch, "foo.vcf.gz")

    write_delta_lake.compact_all_tables(
        ["sample_variant"],
        str(persist),
    )

    table_name = f"{constants.GENOMICS_DB_PREFIX}sample_variant"
    table = deltalake.DeltaTable(persist / table_name)
    assert len(table.file_uris()) == 1
    expected = {
        "vrs_id": "chr1-1000-A",
        "genotype": "0/1",
        "sample_ids": [0, 1],
        constants.SHARED_COLUMNS_VCF_ID: "foo.vcf.gz",
    }
    # Both batches are kept, now in a single compacted file
    assert table.to_pyarrow_table(engine="datafusion").to_pylist() == [
        expected,
        expected,
    ]


def test_compact_all_tables_skips_missing_table(tmp_path):
    persist = tmp_path / "delta"

    write_delta_lake.compact_all_tables(
        ["variant"],
        str(persist),
    )

    assert not persist.exists()
