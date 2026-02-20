import unittest

from hydrate_sample.sample_query import pull_sample_data, SampleDatum


class SampleDataPull(unittest.TestCase):
    def test_pull_sample_data(self):
        csv_path = "test_data/fake_sample_mapping.csv"
        actual_samples = pull_sample_data(
            ["foo", "bar", "dne"], "grch38", "vcf.tar.gz", csv_path
        )
        expected_samples = [
            SampleDatum("foo", "grch38", "vcf.tar.gz", "2020-01-01T00:00:00", "1"),
            SampleDatum("bar", "grch38", "vcf.tar.gz", None, "2"),
            SampleDatum("dne", "grch38", "vcf.tar.gz", None, None),
        ]
        actual_samples = [s.__dict__ for s in actual_samples]
        expected_samples = [s.__dict__ for s in expected_samples]
        self.assertEqual(expected_samples, actual_samples)
