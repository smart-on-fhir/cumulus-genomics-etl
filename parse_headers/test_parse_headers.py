import unittest
from typing import cast

import cyvcf2

from parse_headers import parse_header
from shared import data_types, iceberg_persist


def create_persist_fn(
    vcf_str: str,
    range_str: str,
    annotation_infos: data_types.AnnotationInfoList,
    vcf: data_types.VCFList,
) -> iceberg_persist.PersistFn:
    def persist_fn(add_from: data_types.SchemaBackedDataObject, _: str, __: str):
        table_to_extend: data_types.SchemaBackedDataObject
        table = add_from.table_name()
        if table == "annotation_info":
            table_to_extend = annotation_infos
        elif table == "vcf":
            table_to_extend = vcf
        else:
            return
        for i in range(len(add_from)):
            # This is odd, and I'm sorry.
            if table == "annotation_info":
                annotation_info = cast(data_types.AnnotationInfoList, add_from)
                tup = (
                    annotation_info.key,
                    annotation_info.number,
                    annotation_info.number_long,
                    annotation_info.val_type,
                    annotation_info.description,
                    annotation_info.subindex,
                )
            else:
                tup = add_from.to_tuple(vcf_str, range_str)
            tup = tuple(column[i] for column in tup)
            table_to_extend.add_row(tup)

    return persist_fn


class HeaderParser(unittest.TestCase):
    def test_parse_vcf_headers(self):
        annotation_infos = data_types.AnnotationInfoList()
        vcf_list = data_types.VCFList([], [], [], [])
        vcf_name = "test_integration.vcf.gz"
        range_str = "headers"
        persist_fn = create_persist_fn(vcf_name, range_str, annotation_infos, vcf_list)
        vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
        samples = parse_header.parse_vcf_headers(
            f"test_data/{vcf_name}", vcf, persist_fn, "GRCh38"
        )

        expected_samples = [
            data_types.SampleShell("SAMPLE1", "GRCh38", "test_integration.vcf.gz"),
            data_types.SampleShell("SAMPLE2", "GRCh38", "test_integration.vcf.gz"),
        ]
        expected_annotations = (
            ["AF_gnomAD", "IntAnn", "IHL_VRS", "GT", "DP", "GQ", "AD", "PL"],
            ["A", "1", "1", "1", "1", "1", "R", "G"],
            [
                "Value per alternate allele",
                "Single value",
                "Single value",
                "Single value",
                "Single value",
                "Single value",
                "Value per allele, including reference",
                "Value per genotype (0/0, 0/1, 1/1 ...)",
            ],
            [
                "Float",
                "Integer",
                "String",
                "String",
                "Integer",
                "Integer",
                "Integer",
                "Integer",
            ],
            [
                '"gnomAD allele frequency"',
                '"Integer annotation with single value"',
                '"GA4GH VRS Allele id"',
                '"Genotype"',
                '"Read Depth"',
                '"Genotype Quality"',
                '"Allelic depths"',
                '"Phred-scaled genotype likelihoods"',
            ],
            [
                vcf_name,
                vcf_name,
                vcf_name,
                vcf_name,
                vcf_name,
                vcf_name,
                vcf_name,
                vcf_name,
            ],
            [
                range_str,
                range_str,
                range_str,
                range_str,
                range_str,
                range_str,
                range_str,
                range_str,
            ],
        )
        expected_vcfs = (
            [f"test_data/{vcf_name}"],
            ["ignore"],
            ["GRCh38"],
            [["SAMPLE1", "SAMPLE2"]],
        )
        self.assertEqual(expected_samples, samples)
        self.assertEqual(
            annotation_infos.to_tuple(vcf_name, range_str), expected_annotations
        )
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[0], expected_vcfs[0])
        # skipping datetime comparison
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[2], expected_vcfs[2])
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[3], expected_vcfs[3])

    def test_should_parse_custom_delimiter(self):
        annotation_infos = data_types.AnnotationInfoList()
        vcf_list = data_types.VCFList([], [], [], [])
        vcf_name = "snapper_headers.vcf.gz"
        range_str = "headers"
        vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
        persist_fn = create_persist_fn(vcf_name, range_str, annotation_infos, vcf_list)
        parse_header.parse_vcf_headers(f"test_data/{vcf_name}", vcf, persist_fn, "hg38")

        expected_vcfs = (
            [f"test_data/{vcf_name}"],
            ["ignore"],
            ["hg38"],
            [["BCH-NOT-PHI-1"]],
        )
        expected_annotation_keys = [
            "IHL_ANN__variant_id",
            "IHL_ANN__vrs_allele_id",
            "IHL_ANN__caid",
            "IHL_ANN__vrs_join_status",
            "IHL_ANN__vrs_join_error",
            "IHL_ANN__sidecar_join_recovered",
            "IHL_ANN__sample_id",
            "IHL_ANN__chrom",
            "IHL_ANN__pos",
            "IHL_ANN__ref",
            "IHL_ANN__alt",
            "IHL_ANN__gene",
            "IHL_ANN__hgnc_id",
            "IHL_ANN__transcript",
            "IHL_ANN__selected_transcript_id",
            "IHL_ANN__selected_transcript_source",
            "IHL_ANN__mane_status",
            "IHL_ANN__mane_release",
            "IHL_ANN__consequence_vep",
            "IHL_ANN__consequence_snpeff",
            "IHL_ANN__consequence_discordance",
            "IHL_ANN__reconciliation_gate",
            "IHL_ANN__reconciliation_gate_reason",
            "IHL_ANN__most_severe_consequence",
            "IHL_ANN__reported_consequence",
            "IHL_ANN__hgvsc",
            "IHL_ANN__hgvsp",
            "IHL_ANN__gnomad_af",
            "IHL_ANN__gnomad_release",
            "IHL_ANN__biotype",
            "IHL_ANN__impact",
            "IHL_ANN__clinvar_snapshot_date",
            "IHL_ANN__mane_select_transcript_id",
            "IHL_ANN__mane_plus_clinical_transcript_id",
            "IHL_ANN__canonical_transcript_id",
            "IHL_ANN__gene_symbol",
            "IHL_ANN__revel",
            "IHL_ANN__alphamissense",
            "IHL_ANN__alphamissense_pred",
            "IHL_ANN__esm1b",
            "IHL_ANN__popeve",
            "IHL_ANN__cadd_phred",
            "IHL_ANN__bayesdel_addaf",
            "IHL_ANN__metarnn_score",
            "IHL_ANN__metarnn_pred",
            "IHL_ANN__primateai",
            "IHL_ANN__gnomad_controls_af",
            "IHL_ANN__interpro_domain",
            "IHL_ANN__uniprot_acc",
            "IHL_ANN__aapos",
            "IHL_ANN__alphafold_plddt",
            "IHL_ANN__idr_state",
            "IHL_ANN__dbnsfp_release",
            "IHL_ANN__spliceai_max_delta",
            "IHL_ANN__spliceai_ds_acceptor_gain",
            "IHL_ANN__spliceai_ds_acceptor_loss",
            "IHL_ANN__spliceai_ds_donor_gain",
            "IHL_ANN__spliceai_ds_donor_loss",
            "IHL_ANN__spliceai_distance_50bp",
            "IHL_ANN__clinvar_significance",
            "IHL_ANN__clinvar_review_status",
            "IHL_ANN__clinvar_alleleid",
            "IHL_ANN__gencc_validity_tiers",
            "IHL_ANN__omim_phenotypes",
        ]
        self.assertEqual(annotation_infos.key[47:], expected_annotation_keys)
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[0], expected_vcfs[0])
        # skipping datetime comparison
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[2], expected_vcfs[2])
        self.assertEqual(vcf_list.to_tuple(vcf_name, range_str)[3], expected_vcfs[3])
