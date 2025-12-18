import unittest
from datetime import datetime
from typing import Callable

from cyvcf2 import VCF, Variant
from parse_vcf import _parse_reference_genome_build, batch_process_vcf
from data_types import ParsedVariant, Sample, SampleVariant, Annotation, AnnotationInfo, AthenaTableRow


def get_nth_variant(vcf: VCF, index: int) -> Variant | None:
    for i, variant in enumerate(vcf):
        if i == index:
            return variant
    return None

def create_persist_fn(variants: list[Variant], sample_variants: list[SampleVariant], annotations: list[Annotation], annotation_infos: list[AnnotationInfo]) -> Callable[[list[AthenaTableRow]], None]:
    def persist_fn(add_from: list[AthenaTableRow]):
        if len(add_from) == 0:
            return
        if add_from[0].table_name() == 'variant':
            variants.extend(add_from)
        elif add_from[0].table_name() == 'sample_variant':
            sample_variants.extend(add_from)
        elif add_from[0].table_name() == 'annotation':
            annotations.extend(add_from)
        elif add_from[0].table_name() == 'annotation_info':
            annotation_infos.extend(add_from)
    return persist_fn


class Processing(unittest.TestCase):
    def test_multi_sample(self):
        variants = []
        sample_variants = []
        annotations = []
        annotation_infos = []
        persist_fn = create_persist_fn(variants, sample_variants, annotations, annotation_infos)
        samples = batch_process_vcf('test_multi_sample.vcf', 5000, persist_fn)
        expected_variants = [
            ParsedVariant('chr1', 1000, 'A', ['T', 'C'], 'chr1-1000-A'),
            ParsedVariant('chr2', 2000, 'G', ['A'], 'chr2-2000-G'),
        ]
        self.assertEqual(expected_variants, variants)
        expected_sample_vars = [
            SampleVariant('chr1-1000-A', 0, 1, 'SAMPLE1'),
            SampleVariant('chr1-1000-A', 1, 2, 'SAMPLE2'),
            SampleVariant('chr2-2000-G', 0, 0, 'SAMPLE1'),
            SampleVariant('chr2-2000-G', 0, 1, 'SAMPLE2')
        ]
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations = [
            Annotation('chr1-1000-A', 'AF_gnomAD', (0.07999999821186066, 0.029999999329447746), 'Float', 'A'),
            Annotation('chr2-2000-G', 'AF_gnomAD', 0.18000000715255737, 'Float', 'A'),
        ]
        self.assertEqual(expected_annotations, annotations)
        expected_samples = [
            Sample('SAMPLE1', datetime.today(), 'GRCh38'),
            Sample('SAMPLE2', datetime.today(), 'GRCh38')
        ]
        self.assertEqual(expected_samples, samples)

    def test_no_coverage_sample(self):
        variants = []
        sample_variants = []
        annotations = []
        annotation_infos = []
        persist_fn = create_persist_fn(variants, sample_variants, annotations, annotation_infos)
        samples = batch_process_vcf('test_no_coverage.vcf', 5000, persist_fn)
        expected_variants = [
            # first variant shouldn't show, since all samples are marked as no call for it
            # ParsedVariant('chr1', 1000, 'A', ['T', 'C'], 'chr1-1000-A'),
            ParsedVariant('chr2', 2000, 'G', ['A'], 'chr2-2000-G'),
        ]
        self.assertEqual(expected_variants, variants)
        expected_sample_vars = [
            # discard: no coverage
            # SampleVariant('chr1-1000-A', -1, -1, 'SAMPLE1'),
            SampleVariant('chr2-2000-G', 1, -1, 'SAMPLE1')
        ]
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations = [
            # discard: no coverage
            # Annotation('chr1-1000-A', 'AF_gnomAD', (0.07999999821186066, 0.029999999329447746)),
            Annotation('chr2-2000-G', 'AF_gnomAD', 0.18000000715255737, 'Float', 'A'),
        ]
        self.assertEqual(expected_annotations, annotations)
        expected_samples = [
            Sample('SAMPLE1', datetime.today(), 'GRCh38'),
        ]
        self.assertEqual(expected_samples, samples)

    def test_no_sample(self):
        variants = []
        sample_variants = []
        annotations = []
        annotation_infos = []
        persist_fn = create_persist_fn(variants, sample_variants, annotations, annotation_infos)
        samples = batch_process_vcf('test_no_sample.vcf', 5000, persist_fn)
        expected_coords = [
            ParsedVariant('chr1', 1000, 'A', ['T'], 'chr1-1000-A'),
            ParsedVariant('chr1', 2000, 'G', ['A'], 'chr1-2000-G'),
            ParsedVariant('chr1', 3000, 'C', ['T'], 'chr1-3000-C')
        ]
        self.assertEqual(expected_coords, variants)
        expected_sample_vars = [
            SampleVariant('chr1-1000-A', 0, 1, 'test_no_sample.vcf'),
            SampleVariant('chr1-2000-G', 1, 1, 'test_no_sample.vcf'),
            SampleVariant('chr1-3000-C', 0, 0, 'test_no_sample.vcf'),
        ]
        self.assertEqual(expected_sample_vars, sample_variants)
        expected_annotations = [
            Annotation('chr1-1000-A', 'GT', '0/1', 'String', '1'),
            Annotation('chr1-1000-A', 'DP', 30, 'Integer', '1'),
            Annotation('chr1-2000-G', 'GT', '1/1', 'String', '1'),
            Annotation('chr1-2000-G', 'DP', 25, 'Integer', '1'),
            Annotation('chr1-3000-C', 'GT', '0/0', 'String', '1'),
            Annotation('chr1-3000-C', 'DP', 40, 'Integer', '1'),
        ]
        self.assertEqual(expected_annotations, annotations)
        expected_samples = [
            Sample('test_no_sample.vcf', datetime.today(), 'unknown')
        ]
        self.assertEqual(expected_samples, samples)

    def test_parse_genome_build_valid(self):
        vcf = VCF('test_multi_sample.vcf')
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = 'GRCh38'
        self.assertEqual(expected_build, actual_build)

    def test_parse_genome_build_invalid(self):
        vcf = VCF('test_malformed_reference.vcf')
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = 'my_special_reference_genome'
        self.assertEqual(expected_build, actual_build)

    def test_parse_genome_build_missing(self):
        vcf = VCF('test_no_reference.vcf')
        actual_build = _parse_reference_genome_build(vcf)
        expected_build = 'unknown'
        self.assertEqual(expected_build, actual_build)

if __name__ == '__main__':
    unittest.main()

