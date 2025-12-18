import unittest

from sample.deidentify import get_athena_codes


class Mapper(unittest.TestCase):
    def test_get_fhir_mapping(self):
        file_path = '/home/luke/code/cumulus/cumulus-genomics-etl/test_data/fake_mrn_mapping.csv.gz'
        mrn_list = [
            '111',
            '222',
            '444'
        ]

        actual = get_athena_codes(file_path, mrn_list)
        expected = {
            '111': '46ED1687A16F99142D997112F81D093980A91E71B588397B905BA54961F1B290',
            '222': 'C5BB643ED54ADF8C951556CAE9AC38A1225A79974DFA550E8B51F17E3F7163D6',
            '444': None,
        }
        self.assertEqual(expected, actual)

