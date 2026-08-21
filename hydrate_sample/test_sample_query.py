import unittest

from hydrate_sample import sample_query


class SampleDataPull(unittest.TestCase):
    def test_pull_sample_data(self):
        csv_path = "cloud_formation/cloud_config/mrn_to_sample_id.example.csv"
        actual_samples = sample_query.pull_sample_data(
            ["my_sample", "your_sample", "dne"], "grch38", "vcf.tar.gz", csv_path
        )
        # noinspection PyTypeChecker
        expected_samples = [
            sample_query.SampleDatum(
                "my_sample", "grch38", "vcf.tar.gz", "2020-01-01", "1"
            ),
            sample_query.SampleDatum("your_sample", "grch38", "vcf.tar.gz", None, "2"),
            sample_query.SampleDatum("dne", "grch38", "vcf.tar.gz", None, None),
        ]
        actual_samples = [s.__dict__ for s in actual_samples]
        expected_samples = [s.__dict__ for s in expected_samples]
        self.assertEqual(expected_samples, actual_samples)
