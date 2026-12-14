import binascii
import json

from cumulus_fhir_support import notes

from cli.hydrate_sample import sample_query


def populate_athena_codes(
    file_path: str, samples: list[sample_query.SampleDatum]
) -> list[sample_query.SampleDatum]:
    with open(file_path, encoding="utf-8") as codebook_file:
        codebook = json.load(codebook_file)
    salt = binascii.unhexlify(codebook["id_salt"])

    for sample in samples:
        sample.athena_id = notes.anon_id(sample.mrn, salt) or ""
    return samples
