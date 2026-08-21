from unittest.mock import Mock

import cyvcf2
import pytest

from shared import constants
from vrs_src import vrs


@pytest.mark.parametrize(
    "variant",
    [
        {
            "chrom": "chr1",
            "start": 68896,
            "ref": "G",
            "alt": ["A"],
            "expected_vrs": "ga4gh:VA.xdtWTbyh006_RWUuUIst3qYpGDX_sJe8",
            "build": "GRCh38",
        },
        {
            "chrom": "chr1",
            "start": 3787436,
            "ref": "C",
            "alt": ["T"],
            "expected_vrs": "ga4gh:VA.ICn9wr_o4l1eG-NKXOefC-ixpkWLNJDn",
            "build": "GRCh38",
        },
        {
            "chrom": "chr17",
            "start": 41196311,
            "ref": "A",
            "alt": ["G"],
            "expected_vrs": "ga4gh:VA.HIS6BNCTYnfrD5fytsIky7apwG9MLYfs",
            "build": "GRCh37",
        },
    ],
)
def test_marshall_records_rejects_invalid_messages(variant):
    cy_variant = Mock()
    cy_variant.CHROM = variant["chrom"]
    cy_variant.POS = variant["start"]
    cy_variant.REF = variant["ref"]
    cy_variant.ALT = variant["alt"]
    actual_vrs = vrs.calculate_vrs_id(
        variant=cy_variant,
        build=variant["build"],
        seqrepo_dir="./test_data/seqrepo_test_db",
    )
    assert actual_vrs == variant["expected_vrs"]


@pytest.mark.parametrize(
    "data",
    [
        {
            "vcf_file": "./test_data/test_integration.vcf",
            "vrs_col": "IHL_VRS",
            "vrs_id": "Frank",
        },
        {
            "vcf_file": "./test_data/test_integration.vcf",
            "vrs_col": constants.UNKNOWN,
            "vrs_id": "ga4gh:VA.0kzjJXRtuQzZhKZG81EqLmpMesjSdFs5",
        },
    ],
)
def test_pick_vrs_id_function(data):
    vcf = cyvcf2.VCF(data["vcf_file"])
    vrs_fn = vrs.pick_vrs_id_function(vcf, data["vrs_col"])
    actual_vrs_id = vrs_fn(next(vcf), "GRCh38", "./test_data/seqrepo_test_db")
    assert data["vrs_id"] == actual_vrs_id


def test_get_vrs_id():
    vcf = cyvcf2.VCF("./test_data/test_multi_sample.vcf.gz")
    variant = next(vcf)
    actual = vrs.get_vrs_id(variant, "IHL_VRS")
    assert "A" == actual


def test_no_vrs_id():
    vcf = cyvcf2.VCF("./test_data/test_multi_sample.vcf.gz")
    variant = next(vcf)
    actual = vrs.get_vrs_id(variant, "NO_VRS")
    assert "NOT FOUND" == actual
