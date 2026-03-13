import tempfile
import unittest
from datetime import datetime

import pyarrow.parquet as pq
from cyvcf2 import VCF

from data_types import e_sample_variant_list, e_annotation_list, e_parsed_variant_list
from parse_vcf import batch_process_vcf
from persist import Database
from test_parse_vcf import create_persist_fn


class Persistence(unittest.TestCase):
    def test_write_to_fs(self):
        variants = e_parsed_variant_list()
        sample_variants = e_sample_variant_list()
        annotations = e_annotation_list()
        annotation_info = ([], [], [], [], [])
        vcf = ([], [], [], [])
        persist_fn = create_persist_fn(
            variants, sample_variants, annotations, annotation_info, vcf
        )
        batch_process_vcf(
            file_name="test_data/test_integration.vcf",
            persist_fn=persist_fn,
            persist_header_data=True,
            range_str="chr1:1-9999",
            vcf=VCF("test_data/test_integration.vcf.gz"),
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database("fake_bucket", None, tmpdir)
            variant_path = db.write_to_fs(
                variants, "variant", "test_integration.vcf", "chr1:1:9999"
            )
            sample_variant_path = db.write_to_fs(
                sample_variants, "sample_variant", "test_integration.vcf", "chr1:1:9999"
            )
            annotation_path = db.write_to_fs(
                annotations, "annotation", "test_integration.vcf", "chr1:1:9999"
            )
            annotation_info_path = db.write_to_fs(
                annotation_info,
                "annotation_info",
                "test_integration.vcf",
                "chr1:1:9999",
            )

            variants = pq.read_table(variant_path).to_pylist()
            sample_variants = pq.read_table(sample_variant_path).to_pylist()
            annotations = pq.read_table(annotation_path).to_pylist()
            annotation_info = pq.read_table(annotation_info_path).to_pylist()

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
            expected_annotation_info = [
                {
                    "key": "AF_gnomAD",
                    "number": "A",
                    "number_long": "Value per alternate allele",
                    "val_type": "Float",
                    "description": '"gnomAD allele frequency"',
                },
                {
                    "key": "IntAnn",
                    "number": "1",
                    "number_long": "Single value",
                    "val_type": "Integer",
                    "description": '"Integer annotation with single value"',
                },
                {
                    "key": "GT",
                    "number": "1",
                    "number_long": "Single value",
                    "val_type": "String",
                    "description": '"Genotype"',
                },
                {
                    "key": "DP",
                    "number": "1",
                    "number_long": "Single value",
                    "val_type": "Integer",
                    "description": '"Read Depth"',
                },
                {
                    "key": "GQ",
                    "number": "1",
                    "number_long": "Single value",
                    "val_type": "Integer",
                    "description": '"Genotype Quality"',
                },
                {
                    "key": "AD",
                    "number": "R",
                    "number_long": "Value per allele, including reference",
                    "val_type": "Integer",
                    "description": '"Allelic depths"',
                },
                {
                    "key": "PL",
                    "number": "G",
                    "number_long": "Value per genotype (0/0, 0/1, 1/1 ...)",
                    "val_type": "Integer",
                    "description": '"Phred-scaled genotype likelihoods"',
                },
            ]
            self.assertEqual(expected_annotation_info, annotation_info)
            expected_vcfs = (
                ["test_data/test_integration.vcf"],
                [datetime.now()],
                ["GRCh38"],
                [["SAMPLE1", "SAMPLE2"]],
            )
            self.assertEqual(expected_vcfs[0], vcf[0])
            self.assertEqual(expected_vcfs[2], vcf[2])
            self.assertEqual(expected_vcfs[3], vcf[3])
