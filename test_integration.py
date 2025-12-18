import os
import tempfile
import unittest
from datetime import datetime

import pyarrow.parquet as pq

from lambda_function import process_from_dir
from parse_vcf import SampleVariant, process_vcf
from persist import Database



class Persistence(unittest.TestCase):
    def test_write_to_fs(self):
        variants, sample_variants, annotations, samples, annotation_info = process_vcf('test_integration.vcf')
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database('fake_bucket', None, tmpdir)
            variant_path = db.write_to_fs(variants)
            sample_variant_path = db.write_to_fs(sample_variants)
            annotation_path = db.write_to_fs(annotations)
            annotation_info_path = db.write_to_fs(annotation_info)

            variants = pq.read_table(variant_path).to_pylist()
            sample_variants = pq.read_table(sample_variant_path).to_pylist()
            annotations = pq.read_table(annotation_path).to_pylist()
            annotation_info = pq.read_table(annotation_info_path).to_pylist()

            expected_variants = [
                {'alleles': ['T', 'C'], 'chrom': 'chr1', 'locus': 'chr1-1000-A', 'ref': 'A', 'start': 1000},
                {'alleles': ['A'], 'chrom': 'chr2', 'locus': 'chr2-2000-G', 'ref': 'G', 'start': 2000}
            ]
            self.assertEqual(expected_variants, variants)
            expected_sample_variants = [
                {'allele_1': 0, 'allele_2': 1, 'locus': 'chr1-1000-A', 'sample_id': 'SAMPLE1'},
                {'allele_1': 1, 'allele_2': 2, 'locus': 'chr1-1000-A', 'sample_id': 'SAMPLE2'},
                {'allele_1': 0, 'allele_2': 0, 'locus': 'chr2-2000-G', 'sample_id': 'SAMPLE1'},
                {'allele_1': 0, 'allele_2': 1, 'locus': 'chr2-2000-G', 'sample_id': 'SAMPLE2'}
            ]
            self.assertEqual(expected_sample_variants, sample_variants)
            expected_annotations = [{'key': 'AF_gnomAD', 'locus': 'chr1-1000-A', 'number': 'A', 'val_arr_num': [0.07999999821186066, 0.029999999329447746], 'val_arr_str': [], 'val_num': None, 'val_str': None}, {'key': 'IntAnn', 'locus': 'chr1-1000-A', 'number': '1', 'val_arr_num': [], 'val_arr_str': [], 'val_num': 42.0, 'val_str': None}, {'key': 'AF_gnomAD', 'locus': 'chr2-2000-G', 'number': 'A', 'val_arr_num': [0.18000000715255737], 'val_arr_str': [], 'val_num': None, 'val_str': None}, {'key': 'IntAnn', 'locus': 'chr2-2000-G', 'number': '1', 'val_arr_num': [], 'val_arr_str': [], 'val_num': 42.0, 'val_str': None}]
            self.assertEqual(expected_annotations, annotations)
            expected_annotation_info = [{'key': 'AF_gnomAD', 'number': 'A', 'number_long': 'Value per alternate allele', 'val_type': 'Float', 'description': '"gnomAD allele frequency"'},
 {'key': 'IntAnn', 'number': '1', 'number_long': 'Single value', 'val_type': 'Integer', 'description': '"Integer annotation with single value"'},
 {'key': 'GT', 'number': '1', 'number_long': 'Single value', 'val_type': 'String', 'description': '"Genotype"'},
 {'key': 'DP', 'number': '1', 'number_long': 'Single value', 'val_type': 'Integer', 'description': '"Read Depth"'},
 {'key': 'GQ', 'number': '1', 'number_long': 'Single value', 'val_type': 'Integer', 'description': '"Genotype Quality"'},
 {'key': 'AD', 'number': 'R', 'number_long': 'Value per allele, including reference', 'val_type': 'Integer', 'description': '"Allelic depths"'},
 {'key': 'PL', 'number': 'G', 'number_long': 'Value per genotype (0/0, 0/1, 1/1 ...)', 'val_type': 'Integer', 'description': '"Phred-scaled genotype likelihoods"'}]
            self.assertEqual(expected_annotation_info, annotation_info)

    @unittest.skip('I used this to test a large, problematic VCF. The test is slow, and should not be run for CI stuff')
    def test_batched_write_to_fs(self):
        # you can find this VCF here: https://www.cineca-project.eu/synthetic-data/sdc-africa-h3abionet-v1
        # It's 400MB, so please don't check it in
        vcf = 'CINECA_synthetic_cohort_Africa_H3ABioNet_v1_2021_06_15_uncorrelated_kgp-phase3-v5a.20130502_chr1.vcf'
        vcf = '/mnt/rcfs/Public/AllofBCH.PI_Mandl.Initiated_2019/AllofBCH.PI_Mandl.Initiated_2019.Collected_2023_Q2.vcf.gz'
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Database('fake_bucket', None, tmpdir)
            process_from_dir(vcf, 50000, db.write_to_fs)
        self.assertTrue(True)