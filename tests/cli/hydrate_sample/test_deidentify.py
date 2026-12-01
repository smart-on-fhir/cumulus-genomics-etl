import unittest

from cli.hydrate_sample import deidentify, sample_query


class Mapper(unittest.TestCase):
    def test_get_fhir_mapping(self):
        file_path = "tests/data/fake_mrn_mapping.csv.gz"
        before = [
            sample_query.SampleDatum(1, "1", "GRCh38", "vcf", "", "111", None),
            sample_query.SampleDatum(2, "2", "GRCh38", "vcf", "", "222", None),
            sample_query.SampleDatum(3, "3", "GRCh38", "vcf", "", "444", None),
        ]

        actual = deidentify.populate_athena_codes(file_path, before)
        expected = [
            sample_query.SampleDatum(
                1,
                "1",
                "GRCh38",
                "vcf",
                "",
                "111",
                "46ED1687A16F99142D997112F81D093980A91E71B588397B905BA54961F1B290",
            ),
            sample_query.SampleDatum(
                2,
                "2",
                "GRCh38",
                "vcf",
                "",
                "222",
                "C5BB643ED54ADF8C951556CAE9AC38A1225A79974DFA550E8B51F17E3F7163D6",
            ),
            sample_query.SampleDatum(3, "3", "GRCh38", "vcf", "", "444", None),
        ]
        self.assertEqual(expected, actual)
