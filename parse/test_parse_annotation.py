import unittest
from unittest.mock import MagicMock

from data_types import ParsedVariant, AnnotationInfo, AnnotationList
from parse_annotation import process_annotations


class Persistence(unittest.TestCase):
    def test_process_str_annotation(self):
        variant = MagicMock()
        parsed_variant: ParsedVariant = ("1", 49554, "A", ["G"], "1-49554-A")
        variant.INFO = [("Gene_with_variant", "OR4G4P")]
        meta = {
            "Gene_with_variant": AnnotationInfo(
                "Gene_with_variant", ".", "String", "Brungus"
            )
        }
        actual_annotations = process_annotations(variant, parsed_variant, meta)
        expected_annotations: AnnotationList = (
            ["1-49554-A"],
            ["Gene_with_variant"],
            [None],
            [None],
            [["OR4G4P"]],
            [[]],
        )
        self.assertEqual(expected_annotations, actual_annotations)

    def test_process_num_annotation(self):
        variant = MagicMock()
        parsed_variant: ParsedVariant = ("1", 49554, "A", ["G"], "1-49554-A")
        variant.INFO = [("AC", 123)]
        meta = {"AC": AnnotationInfo("AC", "1", "Integer", "Allele Count")}
        actual_annotations = process_annotations(variant, parsed_variant, meta)
        expected_annotations: AnnotationList = (
            ["1-49554-A"],
            ["AC"],
            [None],
            [123.0],
            [[]],
            [[]],
        )

        self.assertEqual(expected_annotations, actual_annotations)

    def test_process_num_arr_annotation(self):
        variant = MagicMock()
        variant.INFO = [("AN", 3611)]
        parsed_variant: ParsedVariant = ("1", 49554, "A", ["G"], "1-49554-A")
        meta = {"AN": AnnotationInfo("AN", "A", "Integer", "Number of alleles")}
        actual_annotations = process_annotations(variant, parsed_variant, meta)
        expected_annotations: AnnotationList = (
            ["1-49554-A"],
            ["AN"],
            [None],
            [None],
            [[]],
            [[3611]],
        )

        self.assertEqual(expected_annotations, actual_annotations)
