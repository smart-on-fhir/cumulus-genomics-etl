from types import SimpleNamespace
from unittest.mock import Mock, call

from preprocessing.vrs import calculate_vrs_id

SEQUENCE_ID = "ga4gh:SQ.0123456789abcdefghijklmnopqrstuv"
EXPECTED_VRS_ID = "ga4gh:VA.gI25FMIP9ADHm0yjuYyUNa9xpzvayFoX"


def variant(**overrides):
    fields = {"CHROM": "chr1", "POS": 123, "REF": "A", "ALT": ["T"]}
    fields.update(overrides)
    return SimpleNamespace(**fields)


def test_calculate_vrs_id_with_seqrepo_instance():
    seqrepo = Mock()
    seqrepo.translate_identifier.return_value = ["refseq:NC_000001.11", SEQUENCE_ID]

    assert calculate_vrs_id(variant(CHROM="CHR1"), "GRCh38", seqrepo) == EXPECTED_VRS_ID
    assert seqrepo.translate_identifier.call_args_list == [
        call("GRCh38:1"),
        call("GRCh38:GRCh38_1"),
    ]


def test_calculate_vrs_id_uses_second_alias_if_first_is_missing():
    seqrepo = Mock()
    seqrepo.translate_identifier.side_effect = [KeyError("missing"), [SEQUENCE_ID]]

    assert calculate_vrs_id(variant(), "GRCh38", seqrepo) == EXPECTED_VRS_ID


def test_calculate_vrs_id_returns_unknown_without_ga4gh_sequence():
    seqrepo = Mock()
    seqrepo.translate_identifier.side_effect = [
        ["refseq:NC_000001.11"],
        KeyError("missing"),
    ]

    assert calculate_vrs_id(variant(), "GRCh38", seqrepo) == "Unknown"


def test_calculate_vrs_id_warns_and_uses_first_alternate_allele(caplog):
    seqrepo = Mock()
    seqrepo.translate_identifier.return_value = [SEQUENCE_ID]

    assert (
        calculate_vrs_id(variant(ALT=["T", "C"]), "GRCh38", seqrepo) == EXPECTED_VRS_ID
    )
    assert "Variant 1:123:A>T has multiple alternate alleles" in caplog.text
