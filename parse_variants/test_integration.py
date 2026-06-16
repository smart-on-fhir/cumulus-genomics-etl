import tempfile
import unittest

import pyarrow.parquet as pq
import cyvcf2

from parse_variant import batch_process_vcf
from shared import data_types
from shared import persist
from test_parse_variants import create_persist_fn


class Persistence(unittest.TestCase):
    def test_write_to_fs(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(variants, sample_variants, annotations)
        batch_process_vcf(
            file_name="test_data/test_integration.vcf",
            persist_fn=persist_fn,
            range_str="chr1:1-9999",
            vcf=cyvcf2.VCF("test_data/test_integration.vcf.gz"),
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            db = persist.Database("fake_bucket", None, tmpdir)
            variant_path = db.write_to_fs(
                variants, "test_integration.vcf", "chr1:1:9999"
            )
            sample_variant_path = db.write_to_fs(
                sample_variants, "test_integration.vcf", "chr1:1:9999"
            )
            annotation_path = db.write_to_fs(
                annotations, "test_integration.vcf", "chr1:1:9999"
            )

            variants = pq.read_table(variant_path).to_pylist()
            sample_variants = pq.read_table(sample_variant_path).to_pylist()
            annotations = pq.read_table(annotation_path).to_pylist()

            expected_variants = [
                {
                    "alleles": ["T", "C"],
                    "chrom": "chr1",
                    "locus": "chr1-1000-A-T:C",
                    "ref": "A",
                    "start": 1000,
                },
            ]
            self.assertEqual(expected_variants, variants)
            expected_sample_variants = [
                {
                    "allele_1": 0,
                    "allele_2": 1,
                    "locus": "chr1-1000-A-T:C",
                    "sample_id": "SAMPLE1",
                },
                {
                    "allele_1": 1,
                    "allele_2": 2,
                    "locus": "chr1-1000-A-T:C",
                    "sample_id": "SAMPLE2",
                },
            ]
            self.assertEqual(expected_sample_variants, sample_variants)
            expected_annotations = [
                {
                    "key": "AF_gnomAD",
                    "locus": "chr1-1000-A-T:C",
                    "val_arr_num": [0.07999999821186066, 0.029999999329447746],
                    "val_arr_str": [],
                    "val_num": None,
                    "val_str": None,
                },
                {
                    "key": "IntAnn",
                    "locus": "chr1-1000-A-T:C",
                    "val_arr_num": [],
                    "val_arr_str": [],
                    "val_num": 42.0,
                    "val_str": None,
                },
            ]
            self.assertEqual(expected_annotations, annotations)
