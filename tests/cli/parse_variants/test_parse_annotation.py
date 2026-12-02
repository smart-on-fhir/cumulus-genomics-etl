from unittest import mock

import cyvcf2
import pytest

from cli.parse_variants import parse_annotation
from shared import data_types, parse_annotation_headers


def test_process_str_annotation():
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
    expected_annotations.val_arr_strs = [["OR4G4P"]]
    expected_annotations.val_arr_nums = [[]]

    assert expected_annotations.to_tuple("", "") == actual_annotations.to_tuple("", "")


def test_process_num_annotation():
    variant = mock.MagicMock()
    meta = {"AC": data_types.AnnotationInfo("AC", "1", "Float", "")}
    variant.INFO = [("AC", 123)]
    batch = data_types.Batch()
    parse_annotation.process_annotations(variant, "1-49554-A", batch, meta, {}, [])
    actual_annotations = batch.annotations
    expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
    expected_annotations.vrs_ids = ["1-49554-A"]
    expected_annotations.keys = ["AC"]
    expected_annotations.val_arr_strs = [[]]
    expected_annotations.val_arr_nums = [[123.0]]

    assert expected_annotations.to_tuple("", "") == actual_annotations.to_tuple("", "")


def test_process_num_arr_annotation():
    variant = mock.MagicMock()
    meta = {"AN": data_types.AnnotationInfo("AN", "A", "Integer", "")}
    variant.INFO = [("AN", 3611)]
    batch = data_types.Batch()
    parse_annotation.process_annotations(variant, "1-49554-A", batch, meta, {}, [])
    actual_annotations = batch.annotations
    expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
    expected_annotations.vrs_ids = ["1-49554-A"]
    expected_annotations.keys = ["AN"]
    expected_annotations.val_arr_strs = [[]]
    expected_annotations.val_arr_nums = [[3611]]

    assert expected_annotations.to_tuple("", "") == actual_annotations.to_tuple("", "")


@pytest.mark.parametrize(
    ("variant_index", "annotation_key", "expected_strings", "expected_nums"),
    [
        (0, "AC", [], [25.0]),
        (0, "IHL_GENE", ["OR4F5"], []),
        (0, "IHL_CLASS", ["NA"], []),
        (0, "IHL_ANN__hgvsc", ["intron_variant"], []),
        (1, "IHL_ANN__hgvsc", ["intron_variant|potato|tomato"], []),
    ],
)
def test_extract_annotations(
    variant_index, annotation_key, expected_strings, expected_nums
):
    vcf = cyvcf2.VCF("tests/data/snapper_headers.vcf")
    headers = parse_annotation_headers.parse_annotation_headers(vcf)
    meta = parse_annotation_headers.create_annotation_meta_map(headers)
    sub_meta = parse_annotation_headers.create_sub_annotation_meta_map(headers)
    for _ in range(variant_index + 1):
        variant = next(vcf)
    batch = data_types.Batch()
    parse_annotation.process_annotations(
        variant,
        "ga4gh:VA.ogqAbjFCXe_klNzo3uDxC84g66kuWWSy",
        batch,
        meta,
        sub_meta,
        [],
    )

    annotation_index = batch.annotations.keys.index(annotation_key)
    assert expected_strings == batch.annotations.val_arr_strs[annotation_index]
    assert expected_nums == batch.annotations.val_arr_nums[annotation_index]
