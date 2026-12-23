from types import SimpleNamespace
from unittest.mock import Mock, call

import pysam
import pytest

from preprocessing.add_vrs_to_vcf import add_info_tag, get_output_file_name
from preprocessing.vrs import calculate_vrs_id

SEQUENCE_ID = "ga4gh:SQ.0123456789abcdefghijklmnopqrstuv"
EXPECTED_VRS_ID = "ga4gh:VA.gI25FMIP9ADHm0yjuYyUNa9xpzvayFoX"


@pytest.mark.parametrize(
    "vcf_path, output_path, expected",
    [
        ("data/input.vcf.gz", None, "data/input.annotated.vcf.gz"),
        ("data/input.vcf", None, "data/input.annotated.vcf.gz"),
        ("data/input", None, "data/input.annotated.vcf.gz"),
        ("data/input.vcf", "", "data/input.annotated.vcf.gz"),
        ("data/input.vcf.gz", "output/custom.vcf.gz", "output/custom.vcf.gz"),
    ],
)
def test_get_output_file_name(vcf_path, output_path, expected):
    assert get_output_file_name(vcf_path, output_path) == expected


def test_add_info_tag_uses_vcf_position(tmp_path, monkeypatch):
    input_path = tmp_path / "input.vcf"
    output_path = tmp_path / "output.vcf.gz"
    input_path.write_text(
        "##fileformat=VCFv4.2\n"
        "##contig=<ID=1,length=1000>\n"
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
        "1\t123\t.\tA\tT\t.\t.\t.\n"
    )
    seqrepo = Mock()
    seqrepo.translate_identifier.return_value = [SEQUENCE_ID]
    monkeypatch.setattr(
        "preprocessing.add_vrs_to_vcf.SeqRepo", Mock(return_value=seqrepo)
    )

    add_info_tag(str(input_path), "GRCh38", "IHL_VRS", "unused", str(output_path))

    with pysam.VariantFile(str(output_path)) as output:
        record = next(output)
        assert record.pos == 123
        assert record.info["IHL_VRS"] == EXPECTED_VRS_ID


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
