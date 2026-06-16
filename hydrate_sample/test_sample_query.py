import unittest

from hydrate_sample import sample_query


class SampleDataPull(unittest.TestCase):
    def test_pull_sample_data(self):
        csv_path = "test_data/fake_sample_mapping.csv"
        actual_samples = sample_query.pull_sample_data(
            ["foo", "bar", "dne"], "grch38", "vcf.tar.gz", csv_path
        )
        # noinspection PyTypeChecker
        expected_samples = [
            sample_query.SampleDatum(
                "foo", "grch38", "vcf.tar.gz", "2020-01-01T00:00:00", "1"
            ),
            sample_query.SampleDatum("bar", "grch38", "vcf.tar.gz", None, "2"),
            sample_query.SampleDatum("dne", "grch38", "vcf.tar.gz", None, None),
        ]
        actual_samples = [s.__dict__ for s in actual_samples]
        expected_samples = [s.__dict__ for s in expected_samples]
        self.assertEqual(expected_samples, actual_samples)
