import unittest

import cyvcf2
import parse_variant

from shared import constants, data_types, iceberg_persist
from vrs_src import vrs


def get_nth_variant(vcf: cyvcf2.VCF, index: int) -> cyvcf2.Variant | None:
    for i, variant in enumerate(vcf):
        if i == index:
            return variant
    return None


def create_persist_fn(
    variants: data_types.ParsedVariantList,
    sample_variants: data_types.SampleVariantList,
    annotations: data_types.AnnotationList,
) -> iceberg_persist.PersistFn:
    def persist_fn(
        add_from: data_types.SchemaBackedDataObject, range_str: str, vcf_name: str
    ):
        table_to_extend: data_types.SchemaBackedDataObject
        table = add_from.table_name()

        if table == "variant":
            table_to_extend = variants
        elif table == "sample_variant":
            table_to_extend = sample_variants
        elif table == "annotation":
            table_to_extend = annotations
        else:
            return
        for i in range(len(add_from)):
            table_to_extend.add_row(
                tuple(column[i] for column in add_from.to_tuple(vcf_name, range_str))
            )

    return persist_fn


class Processing(unittest.TestCase):
    def test_gene_annotation(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        vcf_name = "test_multi_sample.vcf"
        range_str = ""

        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf = cyvcf2.VCF("test_data/snapper_headers.vcf.gz")

        parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
        vrs_id_fn = lambda variant, _, __: vrs.get_vrs_id(variant, "IHL_VRS")
        parse_variant.parse_variants(
            file_name="test_multi_sample.vcf",
            persist_fn=persist_fn,
            vcf=vcf,
            range_str="",
            vrs_id_fn=vrs_id_fn,
            gene_column="IHL_GENE",
            build="GRCh38",
        )

        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr1"]
        expected_variants.start = [68905]
        expected_variants.ref = ["T"]
        expected_variants.alleles = [["A"]]
        expected_variants.vrs_id = ["ga4gh:VA.ogqAbjFCXe_klNzo3uDxC84g66kuWWSy"]
        expected_variants.gene = ["OR4F5"]

        self.assertEqual(
            expected_variants.to_tuple(vcf_name, range_str),
            variants.to_tuple(vcf_name, range_str),
        )

    def test_multi_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf_name = "test_multi_sample.vcf"
        range_str = ""
        vcf = cyvcf2.VCF("test_data/test_multi_sample.vcf.gz")
        parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
        parse_variant.parse_variants(
            file_name="test_multi_sample.vcf",
            persist_fn=persist_fn,
            vcf=vcf,
            range_str="",
            vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
            gene_column="IHL_GENE",
            build="GRCh38",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr1", "chr2"]
        expected_variants.start = [1000, 2000]
        expected_variants.ref = ["A", "G"]
        expected_variants.alleles = [["T", "C"], ["A"]]
        expected_variants.vrs_id = ["A", "B"]
        expected_variants.gene = [constants.UNKNOWN, constants.UNKNOWN]
        self.assertEqual(
            expected_variants.to_tuple(vcf_name, range_str),
            variants.to_tuple(vcf_name, range_str),
        )

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.vrs_ids = [
            "A",
            "A",
            "B",
            "B",
        ]
        expected_sample_vars.allele_1 = [0, 1, 0, 0]
        expected_sample_vars.allele_2 = [1, 2, 0, 1]
        expected_sample_vars.sample_ids = ["SAMPLE1", "SAMPLE2", "SAMPLE1", "SAMPLE2"]

        self.assertEqual(
            expected_sample_vars.to_tuple(vcf_name, range_str),
            sample_variants.to_tuple(vcf_name, range_str),
        )
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["A", "A", "B", "B"]
        expected_annotations.keys = ["AF_gnomAD", "IHL_VRS", "AF_gnomAD", "IHL_VRS"]
        expected_annotations.val_strs = [None, "A", None, "B"]
        expected_annotations.val_nums = [None, None, None, None]
        expected_annotations.val_arr_strs = [[], [], [], []]
        expected_annotations.val_arr_nums = [
            [0.07999999821186066, 0.029999999329447746],
            [],
            [0.18000000715255737],
            [],
        ]
        self.assertEqual(
            expected_annotations.to_tuple(vcf_name, range_str),
            annotations.to_tuple(vcf_name, range_str),
        )

    def test_no_coverage_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
        vcf_name = "test_no_coverage.vcf.gz"
        range_str = ""
        vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
        parse_variant.parse_variants(
            file_name=vcf_name,
            persist_fn=persist_fn,
            vcf=vcf,
            range_str=range_str,
            vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
            gene_column="IHL_GENE",
            build="GRCh38",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr2"]
        expected_variants.start = [2000]
        expected_variants.ref = ["G"]
        expected_variants.alleles = [["A"]]
        expected_variants.vrs_id = ["B"]
        expected_variants.gene = [constants.UNKNOWN]
        self.assertEqual(
            expected_variants.to_tuple(vcf_name, range_str),
            variants.to_tuple(vcf_name, range_str),
        )

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.vrs_ids = ["B"]
        expected_sample_vars.allele_1 = [1]
        expected_sample_vars.allele_2 = [-1]
        expected_sample_vars.sample_ids = ["SAMPLE1"]
        self.assertEqual(
            expected_sample_vars.to_tuple(vcf_name, range_str),
            sample_variants.to_tuple(vcf_name, range_str),
        )

        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["B", "B"]
        expected_annotations.keys = ["AF_gnomAD", "IHL_VRS"]
        expected_annotations.val_strs = [None, "B"]
        expected_annotations.val_nums = [None, None]
        expected_annotations.val_arr_strs = [[], []]
        expected_annotations.val_arr_nums = [[0.18000000715255737], []]
        self.assertEqual(
            expected_annotations.to_tuple(vcf_name, range_str),
            annotations.to_tuple(vcf_name, range_str),
        )

    def test_no_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf_name = "test_no_sample.vcf.gz"
        range_str = ""
        vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
        parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
        parse_variant.parse_variants(
            file_name=vcf_name,
            persist_fn=persist_fn,
            vcf=vcf,
            range_str=range_str,
            vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
            gene_column="IHL_GENE",
            build="GRCh38",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr1", "chr1", "chr1"]
        expected_variants.start = [1000, 2000, 3000]
        expected_variants.ref = ["A", "G", "C"]
        expected_variants.alleles = [["T"], ["A"], ["T"]]
        expected_variants.vrs_id = ["A", "B", "C"]
        expected_variants.gene = [
            constants.UNKNOWN,
            constants.UNKNOWN,
            constants.UNKNOWN,
        ]
        self.assertEqual(
            expected_variants.to_tuple(vcf_name, range_str),
            variants.to_tuple(vcf_name, range_str),
        )

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.vrs_ids = ["A", "B", "C"]
        expected_sample_vars.allele_1 = [0, 1, 0]
        expected_sample_vars.allele_2 = [1, 1, 0]
        expected_sample_vars.sample_ids = [
            "test_no_sample.vcf.gz",
            "test_no_sample.vcf.gz",
            "test_no_sample.vcf.gz",
        ]
        self.assertEqual(
            expected_sample_vars.to_tuple(vcf_name, range_str),
            sample_variants.to_tuple(vcf_name, range_str),
        )

        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.vrs_ids = ["A", "A", "A", "B", "B", "B", "C", "C", "C"]
        expected_annotations.keys = [
            "GT",
            "DP",
            "IHL_VRS",
            "GT",
            "DP",
            "IHL_VRS",
            "GT",
            "DP",
            "IHL_VRS",
        ]
        expected_annotations.val_strs = [
            "0/1",
            None,
            "A",
            "1/1",
            None,
            "B",
            "0/0",
            None,
            "C",
        ]
        expected_annotations.val_nums = [
            None,
            30.0,
            None,
            None,
            25.0,
            None,
            None,
            40.0,
            None,
        ]
        expected_annotations.val_arr_strs = [[], [], [], [], [], [], [], [], []]
        expected_annotations.val_arr_nums = [[], [], [], [], [], [], [], [], []]
        self.assertEqual(
            expected_annotations.to_tuple(vcf_name, range_str),
            annotations.to_tuple(vcf_name, range_str),
        )


if __name__ == "__main__":
    unittest.main()
