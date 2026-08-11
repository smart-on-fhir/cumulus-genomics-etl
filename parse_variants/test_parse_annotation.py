import unittest
from unittest import mock

import cyvcf2
import parse_annotation

from shared import data_types


class Persistence(unittest.TestCase):
    def test_process_str_annotation(self):
        variant = mock.MagicMock()
        variant.INFO = [("Gene_with_variant", "OR4G4P")]
        meta = {
            "Gene_with_variant": data_types.AnnotationInfo(
                "Gene_with_variant", ".", "String", ""
            )
        }
        batch = data_types.Batch()
        parse_annotation.process_annotations(variant, "1-49554-A", batch, meta, {}, [])
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["1-49554-A"]
        expected_annotations.keys = ["Gene_with_variant"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [None]
        expected_annotations.val_arr_strs = [["OR4G4P"]]
        expected_annotations.val_arr_nums = [[]]

        self.assertEqual(
            expected_annotations.to_tuple("", ""), actual_annotations.to_tuple("", "")
        )

    def test_process_num_annotation(self):
        variant = mock.MagicMock()
        meta = {"AC": data_types.AnnotationInfo("AC", "1", "Float", "")}
        variant.INFO = [("AC", 123)]
        batch = data_types.Batch()
        parse_annotation.process_annotations(variant, "1-49554-A", batch, meta, {}, [])
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["1-49554-A"]
        expected_annotations.keys = ["AC"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [123.0]
        expected_annotations.val_arr_strs = [[]]
        expected_annotations.val_arr_nums = [[]]

        self.assertEqual(
            expected_annotations.to_tuple("", ""), actual_annotations.to_tuple("", "")
        )

    def test_process_num_arr_annotation(self):
        variant = mock.MagicMock()
        meta = {"AN": data_types.AnnotationInfo("AN", "A", "Integer", "")}
        variant.INFO = [("AN", 3611)]
        batch = data_types.Batch()
        parse_annotation.process_annotations(variant, "1-49554-A", batch, meta, {}, [])
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["1-49554-A"]
        expected_annotations.keys = ["AN"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [None]
        expected_annotations.val_arr_strs = [[]]
        expected_annotations.val_arr_nums = [[3611]]

        self.assertEqual(
            expected_annotations.to_tuple("", ""), actual_annotations.to_tuple("", "")
        )

    def test_get_vrs_id(self):
        vcf = cyvcf2.VCF("./test_data/test_multi_sample.vcf.gz")
        variant = next(vcf)
        actual = parse_annotation.get_vrs_id(variant, "IHL_VRS")
        self.assertEqual("A", actual)

    def test_no_vrs_id(self):
        vcf = cyvcf2.VCF("./test_data/test_multi_sample.vcf.gz")
        variant = next(vcf)
        actual = parse_annotation.get_vrs_id(variant, "NO_VRS")
        self.assertEqual("NOT FOUND", actual)
