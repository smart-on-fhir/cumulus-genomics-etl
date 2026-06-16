import unittest

from cyvcf2 import VCF, Variant

from data_types import (
    AnnotationList,
    SampleVariantList,
    ParsedVariantList,
    e_sample_variant_list,
    e_parsed_variant_list,
    e_annotation_list,
    VCFSchemaList,
)
from parse_variants.persist import PersistFn
from parse_vcf import batch_process_vcf, _parse_reference_genome_build


def get_nth_variant(vcf: VCF, index: int) -> Variant | None:
    for i, variant in enumerate(vcf):
        if i == index:
            return variant
    return None


def create_persist_fn(
    variants: ParsedVariantList,
    sample_variants: SampleVariantList,
    annotations: AnnotationList,
    annotation_infos: tuple,
    vcf: VCFSchemaList,
) -> PersistFn:
    def persist_fn(add_from: tuple, table: str, range_str: str, vcf_name: str):
        table_to_extend: tuple = ()
        if len(add_from) == 0:
            return ":("
        if table == "variant":
            table_to_extend = variants
        elif table == "sample_variant":
            table_to_extend = sample_variants
        elif table == "annotation":
            table_to_extend = annotations
        elif table == "annotation_info":
            table_to_extend = annotation_infos
        elif table == "vcf":
            table_to_extend = vcf
        for i, column in enumerate(table_to_extend):
            table_to_extend[i].extend(add_from[i])
        return ":)"

    return persist_fn


class Processing(unittest.TestCase):
    def test_multi_sample(self):
        variants = e_parsed_variant_list()
        sample_variants = e_sample_variant_list()
        annotations = e_annotation_list()
        annotation_infos = ()
        vcf = ([], [], [], [])
        persist_fn = create_persist_fn(
            variants, sample_variants, annotations, annotation_infos, vcf
        )
        vcf = VCF("test_data/test_multi_sample.vcf.gz")
        batch_process_vcf(
            file_name="test_multi_sample.vcf",
            persist_fn=persist_fn,
            persist_header_data=True,
            vcf=vcf,
            range_str="",
        )
        expected_variants: ParsedVariantList = (
            ["chr1", "chr2"],
            [1000, 2000],
            ["A", "G"],
            [["T", "C"], ["A"]],
            ["chr1-1000-A-T:C", "chr2-2000-G-A"],
        )
        self.assertEqual(expected_variants, variants)
        expected_sample_vars: SampleVariantList = (
            ["chr1-1000-A-T:C", "chr1-1000-A-T:C", "chr2-2000-G-A", "chr2-2000-G-A"],
            [0, 1, 0, 0],
            [1, 2, 0, 1],
            ["SAMPLE1", "SAMPLE2", "SAMPLE1", "SAMPLE2"],
        )
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations: AnnotationList = (
            ["chr1-1000-A-T:C", "chr2-2000-G-A"],
            ["AF_gnomAD", "AF_gnomAD"],
            [None, None],
            [None, None],
            [[], []],
            [[0.07999999821186066, 0.029999999329447746], [0.18000000715255737]],
        )
        self.assertEqual(expected_annotations, annotations)

    def test_no_coverage_sample(self):
        variants = e_parsed_variant_list()
        sample_variants = e_sample_variant_list()
        annotations = e_annotation_list()
        annotation_infos = ()
        vcf = ([], [], [], [])
        persist_fn = create_persist_fn(
            variants, sample_variants, annotations, annotation_infos, vcf
        )
        vcf = VCF("test_data/test_no_coverage.vcf.gz")
        batch_process_vcf(
            file_name="test_no_coverage.vcf",
            persist_fn=persist_fn,
            persist_header_data=True,
            vcf=vcf,
            range_str="",
        )
        expected_variants: ParsedVariantList = (
            ["chr2"],
            [2000],
            ["G"],
            [["A"]],
            ["chr2-2000-G-A"],
        )
        self.assertEqual(expected_variants, variants)
        expected_sample_vars: SampleVariantList = (
            ["chr2-2000-G-A"],
            [1],
            [-1],
            ["SAMPLE1"],
        )
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations: AnnotationList = (
            ["chr2-2000-G-A"],
            ["AF_gnomAD"],
            [None],
            [None],
            [[]],
            [[0.18000000715255737]],
        )
        self.assertEqual(expected_annotations, annotations)

    def test_no_sample(self):
        variants = e_parsed_variant_list()
        sample_variants = e_sample_variant_list()
        annotations = e_annotation_list()
        annotation_infos = ()
        vcf = ([], [], [], [])
        persist_fn = create_persist_fn(
            variants, sample_variants, annotations, annotation_infos, vcf
        )
        vcf = VCF("test_data/test_no_sample.vcf.gz")
        batch_process_vcf(
            file_name="test_no_sample.vcf",
            persist_fn=persist_fn,
            persist_header_data=True,
            vcf=vcf,
            range_str="",
        )
        expected_coords: ParsedVariantList = (
            ["chr1", "chr1", "chr1"],
            [1000, 2000, 3000],
            ["A", "G", "C"],
            [["T"], ["A"], ["T"]],
            ["chr1-1000-A-T", "chr1-2000-G-A", "chr1-3000-C-T"],
        )
        self.assertEqual(expected_coords, variants)
        expected_sample_vars: SampleVariantList = (
            [
                "chr1-1000-A-T",
                "chr1-2000-G-A",
                "chr1-3000-C-T",
            ],
            [0, 1, 0],
            [1, 1, 0],
            ["test_no_sample.vcf", "test_no_sample.vcf", "test_no_sample.vcf"],
        )
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations: AnnotationList = (
            [
                "chr1-1000-A-T",
                "chr1-1000-A-T",
                "chr1-2000-G-A",
                "chr1-2000-G-A",
                "chr1-3000-C-T",
                "chr1-3000-C-T",
            ],
            ["GT", "DP", "GT", "DP", "GT", "DP"],
            ["0/1", None, "1/1", None, "0/0", None],
            [None, 30, None, 25, None, 40],
            [[], [], [], [], [], []],
            [[], [], [], [], [], []],
        )
        self.assertEqual(expected_annotations, annotations)

    def test_parse_genome_build_valid(self):
        vcf = VCF("test_data/test_multi_sample.vcf")
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = "GRCh38"
        self.assertEqual(expected_build, actual_build)

    def test_parse_genome_build_invalid(self):
        vcf = VCF("test_data/test_malformed_reference.vcf")
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = "my_special_reference_genome"
        self.assertEqual(expected_build, actual_build)

    def test_parse_genome_build_missing(self):
        vcf = VCF("test_data/test_no_reference.vcf")
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = "unknown"
        self.assertEqual(expected_build, actual_build)


if __name__ == "__main__":
    unittest.main()
