import unittest
from unittest.mock import MagicMock

from shared import data_types
from parse_annotation import process_annotations


class Persistence(unittest.TestCase):
    def test_process_str_annotation(self):
        variant = MagicMock()
        variant.INFO = [("Gene_with_variant", "OR4G4P")]
        meta = {
            "Gene_with_variant": data_types.AnnotationInfo(
                "Gene_with_variant", ".", "String", ""
            )
        }
        batch = data_types.Batch()
        process_annotations(variant, "1-49554-A", batch, meta)
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = ["1-49554-A"]
        expected_annotations.keys = ["Gene_with_variant"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [None]
        expected_annotations.val_arr_strs = [["OR4G4P"]]
        expected_annotations.val_arr_nums = [[]]

        self.assertEqual(expected_annotations.to_tuple(), actual_annotations.to_tuple())

    def test_process_num_annotation(self):
        variant = MagicMock()
        meta = {"AC": data_types.AnnotationInfo("AC", "1", "Float", "")}
        variant.INFO = [("AC", 123)]
        batch = data_types.Batch()
        process_annotations(variant, "1-49554-A", batch, meta)
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = ["1-49554-A"]
        expected_annotations.keys = ["AC"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [123.0]
        expected_annotations.val_arr_strs = [[]]
        expected_annotations.val_arr_nums = [[]]

        self.assertEqual(expected_annotations.to_tuple(), actual_annotations.to_tuple())

    def test_process_num_arr_annotation(self):
        variant = MagicMock()
        meta = {"AN": data_types.AnnotationInfo("AN", "A", "Integer", "")}
        variant.INFO = [("AN", 3611)]
        batch = data_types.Batch()
        process_annotations(variant, "1-49554-A", batch, meta)
        actual_annotations = batch.annotations
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = ["1-49554-A"]
        expected_annotations.keys = ["AN"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [None]
        expected_annotations.val_arr_strs = [[]]
        expected_annotations.val_arr_nums = [[3611]]

        self.assertEqual(expected_annotations.to_tuple(), actual_annotations.to_tuple())
