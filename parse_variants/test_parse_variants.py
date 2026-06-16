import unittest

from cyvcf2 import VCF, Variant

from shared import data_types
from shared import persist
from parse_variant import batch_process_vcf


def get_nth_variant(vcf: VCF, index: int) -> Variant | None:
    for i, variant in enumerate(vcf):
        if i == index:
            return variant
    return None


def create_persist_fn(
    variants: data_types.ParsedVariantList,
    sample_variants: data_types.SampleVariantList,
    annotations: data_types.AnnotationList,
) -> persist.PersistFn:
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
            return ":("
        for i in range(len(add_from)):
            table_to_extend.add_row(tuple(column[i] for column in add_from.to_tuple()))
        return ":)"

    return persist_fn


class Processing(unittest.TestCase):
    def test_multi_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf = VCF("test_data/test_multi_sample.vcf.gz")
        batch_process_vcf(
            file_name="test_multi_sample.vcf",
            persist_fn=persist_fn,
            vcf=vcf,
            range_str="",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr1", "chr2"]
        expected_variants.start = [1000, 2000]
        expected_variants.ref = ["A", "G"]
        expected_variants.alleles = [["T", "C"], ["A"]]
        expected_variants.locus = ["chr1-1000-A-T:C", "chr2-2000-G-A"]
        self.assertEqual(expected_variants.to_tuple(), variants.to_tuple())

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.loci = [
            "chr1-1000-A-T:C",
            "chr1-1000-A-T:C",
            "chr2-2000-G-A",
            "chr2-2000-G-A",
        ]
        expected_sample_vars.allele_1 = [0, 1, 0, 0]
        expected_sample_vars.allele_2 = [1, 2, 0, 1]
        expected_sample_vars.sample_ids = ["SAMPLE1", "SAMPLE2", "SAMPLE1", "SAMPLE2"]

        self.assertEqual(expected_sample_vars.to_tuple(), sample_variants.to_tuple())
        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = ["chr1-1000-A-T:C", "chr2-2000-G-A"]
        expected_annotations.keys = ["AF_gnomAD", "AF_gnomAD"]
        expected_annotations.val_strs = [None, None]
        expected_annotations.val_nums = [None, None]
        expected_annotations.val_arr_strs = [[], []]
        expected_annotations.val_arr_nums = [
            [0.07999999821186066, 0.029999999329447746],
            [0.18000000715255737],
        ]
        self.assertEqual(expected_annotations.to_tuple(), annotations.to_tuple())

    def test_no_coverage_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf = VCF("test_data/test_no_coverage.vcf.gz")
        batch_process_vcf(
            file_name="test_no_coverage.vcf",
            persist_fn=persist_fn,
            vcf=vcf,
            range_str="",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr2"]
        expected_variants.start = [2000]
        expected_variants.ref = ["G"]
        expected_variants.alleles = [["A"]]
        expected_variants.locus = ["chr2-2000-G-A"]
        self.assertEqual(expected_variants.to_tuple(), variants.to_tuple())

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.loci = ["chr2-2000-G-A"]
        expected_sample_vars.allele_1 = [1]
        expected_sample_vars.allele_2 = [-1]
        expected_sample_vars.sample_ids = ["SAMPLE1"]
        self.assertEqual(expected_sample_vars.to_tuple(), sample_variants.to_tuple())

        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = ["chr2-2000-G-A"]
        expected_annotations.keys = ["AF_gnomAD"]
        expected_annotations.val_strs = [None]
        expected_annotations.val_nums = [None]
        expected_annotations.val_arr_strs = [[]]
        expected_annotations.val_arr_nums = [[0.18000000715255737]]
        self.assertEqual(expected_annotations.to_tuple(), annotations.to_tuple())

    def test_no_sample(self):
        variants = data_types.ParsedVariantList()
        sample_variants = data_types.SampleVariantList()
        annotations = data_types.AnnotationList()
        persist_fn = create_persist_fn(
            variants,
            sample_variants,
            annotations,
        )
        vcf = VCF("test_data/test_no_sample.vcf.gz")
        batch_process_vcf(
            file_name="test_no_sample.vcf",
            persist_fn=persist_fn,
            vcf=vcf,
            range_str="",
        )
        expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
        expected_variants.chrom = ["chr1", "chr1", "chr1"]
        expected_variants.start = [1000, 2000, 3000]
        expected_variants.ref = ["A", "G", "C"]
        expected_variants.alleles = [["T"], ["A"], ["T"]]
        expected_variants.locus = ["chr1-1000-A-T", "chr1-2000-G-A", "chr1-3000-C-T"]
        self.assertEqual(expected_variants.to_tuple(), variants.to_tuple())

        expected_sample_vars: data_types.SampleVariantList = (
            data_types.SampleVariantList()
        )
        expected_sample_vars.loci = [
            "chr1-1000-A-T",
            "chr1-2000-G-A",
            "chr1-3000-C-T",
        ]
        expected_sample_vars.allele_1 = [0, 1, 0]
        expected_sample_vars.allele_2 = [1, 1, 0]
        expected_sample_vars.sample_ids = [
            "test_no_sample.vcf",
            "test_no_sample.vcf",
            "test_no_sample.vcf",
        ]
        self.assertEqual(expected_sample_vars.to_tuple(), sample_variants.to_tuple())

        expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
        expected_annotations.loci = [
            "chr1-1000-A-T",
            "chr1-1000-A-T",
            "chr1-2000-G-A",
            "chr1-2000-G-A",
            "chr1-3000-C-T",
            "chr1-3000-C-T",
        ]
        expected_annotations.keys = ["GT", "DP", "GT", "DP", "GT", "DP"]
        expected_annotations.val_strs = ["0/1", None, "1/1", None, "0/0", None]
        expected_annotations.val_nums = [None, 30, None, 25, None, 40]
        expected_annotations.val_arr_strs = [[], [], [], [], [], []]
        expected_annotations.val_arr_nums = [[], [], [], [], [], []]
        self.assertEqual(expected_annotations.to_tuple(), annotations.to_tuple())


if __name__ == "__main__":
    unittest.main()
