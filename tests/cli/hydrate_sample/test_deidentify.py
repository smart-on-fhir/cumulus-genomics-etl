import json

import pytest

from cli.hydrate_sample import deidentify, sample_query


def test_populate_athena_codes(tmp_path):
    codebook = tmp_path / "codebook.json"
    codebook.write_text(
        json.dumps({"version": 1, "id_salt": "0b" * 20, "codebook_id": "example"})
    )
    samples = [
        sample_query.SampleDatum(1, "1", "GRCh38", "vcf", "", "Hi There", None),
        sample_query.SampleDatum(2, "2", "GRCh38", "vcf", "", None, None),
        sample_query.SampleDatum(3, "3", "GRCh38", "vcf", "", "", None),
    ]

    actual = deidentify.populate_athena_codes(str(codebook), samples)
    # RFC 4231 HMAC-SHA256 test case 1.
    assert (
        actual[0].athena_id
        == "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
    )
    assert [sample.athena_id for sample in actual[1:]] == ["", ""]


def test_invalid_hex_salt_fails(tmp_path):
    codebook = tmp_path / "codebook.json"
    codebook.write_text('{"id_salt": "not hex"}')
    with pytest.raises(ValueError):
        deidentify.populate_athena_codes(str(codebook), [])
