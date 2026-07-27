import unittest

from deidentify import populate_athena_codes

from hydrate_sample import sample_query


class Mapper(unittest.TestCase):
    def test_get_fhir_mapping(self):
        file_path = "test_data/fake_mrn_mapping.csv.gz"
        mrn_list = [
            sample_query.SampleDatum("", "", "", "", "111"),
            sample_query.SampleDatum("", "", "", "", "222"),
            sample_query.SampleDatum("", "", "", "", "444"),
        ]

        actual = populate_athena_codes(file_path, mrn_list)
        expected = list(mrn_list)
        mrn_list[
            0
        ].athena_id = "46ED1687A16F99142D997112F81D093980A91E71B588397B905BA54961F1B290"
        mrn_list[
            1
        ].athena_id = "C5BB643ED54ADF8C951556CAE9AC38A1225A79974DFA550E8B51F17E3F7163D6"
        self.assertEqual(expected, actual)
