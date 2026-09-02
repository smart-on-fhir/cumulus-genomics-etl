import tempfile
import unittest

import cyvcf2
import parse_variant
import test_parse_variants

from shared import constants, data_types, iceberg_persist
from vrs_src import vrs


class Persistence(unittest.TestCase):
    def test_write_to_fs(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = test_parse_variants.create_persist_fn(
            variants, sample_variants, annotations
        )
        vcf = cyvcf2.VCF("test_data/test_integration.vcf.gz")
        parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
        parse_variant.parse_variants(
            file_name="test_data/test_integration.vcf",
            persist_fn=persist_fn,
            range_str="chr1:1-9999",
            vcf=vcf,
            vrs_id_fn=vrs.pick_vrs_id_function(vcf, "IHL_VRS"),
            gene_column=constants.UNKNOWN,
            build="GRCh38",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            db = iceberg_persist.Database("fake_bucket", None, tmpdir)
            db.write_to_fs_iceberg(variants, "chr1:1:9999", "test_integration.vcf")
            db.write_to_fs_iceberg(
                sample_variants, "chr1:1:9999", "test_integration.vcf"
            )
            db.write_to_fs_iceberg(annotations, "chr1:1:9999", "test_integration.vcf")
            catalog = db.catalog
            assert catalog is not None

            variants = (
                catalog.load_table("default.variant").scan().to_arrow().to_pylist()
            )
            sample_variants = (
                catalog.load_table("default.sample_variant")
                .scan()
                .to_arrow()
                .to_pylist()
            )
            annotations = (
                catalog.load_table("default.annotation").scan().to_arrow().to_pylist()
            )

            expected_variants = [
                {
                    "alleles": ["T", "C"],
                    "chrom": "chr1",
                    "vrs_id": "Frank",
                    "ref": "A",
                    "start": 1000,
                    "gene": constants.UNKNOWN,
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
            ]
            self.assertEqual(expected_variants, variants)
            expected_sample_variants = [
                {
                    "allele_1": 0,
                    "allele_2": 1,
                    "vrs_id": "Frank",
                    "sample_id": "SAMPLE1",
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
                {
                    "allele_1": 1,
                    "allele_2": 2,
                    "vrs_id": "Frank",
                    "sample_id": "SAMPLE2",
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
            ]
            self.assertEqual(expected_sample_variants, sample_variants)
            expected_annotations = [
                {
                    "key": "AF_gnomAD",
                    "vrs_id": "Frank",
                    "val_arr_num": [0.07999999821186066, 0.029999999329447746],
                    "val_arr_str": [],
                    "val_num": None,
                    "val_str": None,
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
                {
                    "key": "IntAnn",
                    "vrs_id": "Frank",
                    "val_arr_num": [],
                    "val_arr_str": [],
                    "val_num": 42.0,
                    "val_str": None,
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
                {
                    "key": "IHL_VRS",
                    "vrs_id": "Frank",
                    "val_arr_num": [],
                    "val_arr_str": [],
                    "val_num": None,
                    "val_str": "Frank",
                    constants.SHARED_COLUMNS_RUN_ID: "test_integration.vcf",
                    constants.SHARED_COLUMNS_CHUNK_ID: "chr1:1:9999",
                },
            ]
            self.assertEqual(expected_annotations, annotations)
