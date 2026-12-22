import pathlib
import shutil

import deltalake
import pytest

from cli import variant_cli
from shared import constants


def test_chromosome_counts_from_standalone_index(tmp_path):
    index = tmp_path / "custom.tbi"
    shutil.copyfile("tests/data/test_no_sample.vcf.gz.tbi", index)

    assert variant_cli.calculate_chromosome_counts(
        str(tmp_path / "missing.vcf.gz"), str(index)
    ) == {"chr1": 4}


def test_chromosome_counts_without_index(tmp_path):
    vcf = tmp_path / "unindexed.vcf.gz"
    shutil.copyfile("tests/data/test_integration.vcf.gz", vcf)

    with pytest.raises(RuntimeError, match="No TBI file found"):
        variant_cli.calculate_chromosome_counts(str(vcf))


def test_run_vcf_parse(tmpdir):
    vcf_path = "tests/data/test_integration.vcf.gz"
    persist_path = pathlib.Path(tmpdir) / "test_integration"

    variant_cli.run_vcf_parse(
        vcf_path=vcf_path,
        persist_path=str(persist_path),
        vrs_id_col="IHL_VRS",
    )

    def read_rows(table_name):
        return (
            deltalake.DeltaTable(
                persist_path / f"{constants.GENOMICS_DB_PREFIX}{table_name}"
            )
            .to_pyarrow_table(engine="datafusion")
            .to_pylist()
        )

    variant_rows = sorted(read_rows("variant"), key=lambda row: row["vrs_id"])
    assert variant_rows == [
        {
            "chrom": "chr1",
            "start": 1000,
            "ref": "A",
            "alleles": ["T", "C"],
            "vrs_id": "Frank",
            "gene": constants.UNKNOWN,
        },
        {
            "chrom": "chr2",
            "start": 2000,
            "ref": "G",
            "alleles": ["A"],
            "vrs_id": "Steve",
            "gene": constants.UNKNOWN,
        },
    ]
    sample_variant_rows = sorted(
        read_rows("sample_variant"),
        key=lambda row: (row["vrs_id"], row["genotype"]),
    )
    assert sample_variant_rows == [
        {
            "genotype": "0/1",
            "sample_ids": [0],
            "vcf_id": vcf_path,
            "vrs_id": "Frank",
        },
        {
            "genotype": "1/2",
            "sample_ids": [1],
            "vcf_id": vcf_path,
            "vrs_id": "Frank",
        },
        {
            "genotype": "0/1",
            "sample_ids": [1],
            "vcf_id": vcf_path,
            "vrs_id": "Steve",
        },
    ]

    annotation_rows = sorted(
        read_rows("annotation"),
        key=lambda row: (
            row["vrs_id"],
            {"AF_gnomAD": 0, "IntAnn": 1, "IHL_VRS": 2}[row["key"]],
        ),
    )
    assert annotation_rows == [
        {
            "key": "AF_gnomAD",
            "val_arr_num": [0.07999999821186066, 0.029999999329447746],
            "val_arr_str": [],
            "vrs_id": "Frank",
        },
        {"key": "IntAnn", "val_arr_num": [42.0], "val_arr_str": [], "vrs_id": "Frank"},
        {
            "key": "IHL_VRS",
            "val_arr_num": [],
            "val_arr_str": ["Frank"],
            "vrs_id": "Frank",
        },
        {
            "key": "AF_gnomAD",
            "val_arr_num": [0.18000000715255737],
            "val_arr_str": [],
            "vrs_id": "Steve",
        },
        {"key": "IntAnn", "val_arr_num": [42.0], "val_arr_str": [], "vrs_id": "Steve"},
        {
            "key": "IHL_VRS",
            "val_arr_num": [],
            "val_arr_str": ["Steve"],
            "vrs_id": "Steve",
        },
    ]
