import pathlib

import pyarrow.parquet as pq

from parse_variants import variant_cli
from shared import constants


def test_run_vcf_parse(tmpdir):
    vcf_path = "test_data/test_integration.vcf"
    persist_path = pathlib.Path(tmpdir) / "test_integration"

    variant_cli.run_vcf_parse(
        vcf_path=vcf_path,
        persist_path=str(persist_path),
        vcf_build="GRCh38",
        vrs_id_col="IHL_VRS",
    )

    parquet_files = {
        table_name: next(persist_path.glob(f"{table_name}_*.parquet"))
        for table_name in ("variant", "sample_variant", "annotation")
    }

    variant_rows = pq.read_table(parquet_files["variant"]).to_pylist()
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

    sample_variant_rows = pq.read_table(parquet_files["sample_variant"]).to_pylist()
    assert sample_variant_rows == [
        {
            "genotype": "0/1",
            "sample_ids": ["SAMPLE1"],
            "vcf_id": "test_data/test_integration.vcf",
            "vrs_id": "Frank",
        },
        {
            "genotype": "1/2",
            "sample_ids": ["SAMPLE2"],
            "vcf_id": "test_data/test_integration.vcf",
            "vrs_id": "Frank",
        },
        {
            "genotype": "0/0",
            "sample_ids": ["SAMPLE1"],
            "vcf_id": "test_data/test_integration.vcf",
            "vrs_id": "Steve",
        },
        {
            "genotype": "0/1",
            "sample_ids": ["SAMPLE2"],
            "vcf_id": "test_data/test_integration.vcf",
            "vrs_id": "Steve",
        },
    ]

    annotation_rows = pq.read_table(parquet_files["annotation"]).to_pylist()
    assert annotation_rows == [
        {
            "vrs_id": "Frank",
            "key": "AF_gnomAD",
            "val_str": None,
            "val_num": None,
            "val_arr_str": [],
            "val_arr_num": [0.07999999821186066, 0.029999999329447746],
        },
        {
            "vrs_id": "Frank",
            "key": "IntAnn",
            "val_str": None,
            "val_num": 42.0,
            "val_arr_str": [],
            "val_arr_num": [],
        },
        {
            "vrs_id": "Frank",
            "key": "IHL_VRS",
            "val_str": "Frank",
            "val_num": None,
            "val_arr_str": [],
            "val_arr_num": [],
        },
        {
            "vrs_id": "Steve",
            "key": "AF_gnomAD",
            "val_str": None,
            "val_num": None,
            "val_arr_str": [],
            "val_arr_num": [0.18000000715255737],
        },
        {
            "vrs_id": "Steve",
            "key": "IntAnn",
            "val_str": None,
            "val_num": 42.0,
            "val_arr_str": [],
            "val_arr_num": [],
        },
        {
            "vrs_id": "Steve",
            "key": "IHL_VRS",
            "val_str": "Steve",
            "val_num": None,
            "val_arr_str": [],
            "val_arr_num": [],
        },
    ]
