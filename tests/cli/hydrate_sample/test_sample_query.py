import unittest

from cli.hydrate_sample import sample_query
from shared import data_types


class SampleDataPull(unittest.TestCase):
    def test_pull_sample_data(self):
        csv_path = "cloud_formation/cloud_config/mrn_to_sample_id.example.csv"
        actual_samples = sample_query.pull_sample_data(
            [
                data_types.SampleIndexPair(sample_id="my_sample", sample_index=0),
                data_types.SampleIndexPair(sample_id="your_sample", sample_index=1),
                data_types.SampleIndexPair(sample_id="dne", sample_index=2),
            ],
            "grch38",
            "vcf.tar.gz",
            csv_path,
        )
        # noinspection PyTypeChecker
        expected_samples = [
            sample_query.SampleDatum(
                0, "my_sample", "grch38", "vcf.tar.gz", "2020-01-01", "1", None
            ),
            sample_query.SampleDatum(
                1, "your_sample", "grch38", "vcf.tar.gz", None, "2", None
            ),
            sample_query.SampleDatum(
                2, "dne", "grch38", "vcf.tar.gz", None, None, None
            ),
        ]
        actual_samples = [s.__dict__ for s in actual_samples]
        expected_samples = [s.__dict__ for s in expected_samples]
        self.assertEqual(expected_samples, actual_samples)
