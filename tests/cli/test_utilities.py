from unittest import mock

import pytest

from cli import utilities

GENOMICS_ENV = {
    "MAPPING_BUCKET": "mapping-bucket",
    "DEFAULT_VCF_BUILD": "GRCh38",
    "DEFAULT_PERSIST_PATH": "s3://output-bucket/delta",
}


@pytest.fixture(autouse=True)
def reset_genomics_env(monkeypatch):
    for name in GENOMICS_ENV:
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    "vcf_build, mrn_mapping_path, codebook_json, persist_path, expected_error",
    [
        ("GRCh38", "mapping.csv", "codebook.json", "/output", None),
        ("GRCh38", "mapping.csv", None, "/output", "--codebook-json is required.\n"),
        (
            "GRCh38",
            None,
            "codebook.json",
            "/output",
            "--mrn-mapping-path is required.\n",
        ),
        (
            None,
            "mapping.csv",
            "codebook.json",
            "/output",
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set.\n",
        ),
        (
            "GRCh38",
            "mapping.csv",
            "codebook.json",
            None,
            "--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set.",
        ),
        (
            None,
            None,
            None,
            None,
            "--codebook-json is required.\n--mrn-mapping-path is required.\n--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set.\n--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set.",
        ),
    ],
)
def test_validate_header_args(
    vcf_build, mrn_mapping_path, codebook_json, persist_path, expected_error
):
    parser = mock.Mock()

    utilities.validate_header_args(
        parser, vcf_build, mrn_mapping_path, codebook_json, persist_path
    )

    if expected_error is None:
        parser.error.assert_not_called()
    else:
        parser.error.assert_called_once_with(expected_error)


@pytest.mark.parametrize(
    "vcf_build, gene_col, persist_path, expected_error, warns",
    [
        ("GRCh38", "GENE", "/output", None, False),
        ("GRCh38", None, "/output", None, True),
        (
            None,
            "GENE",
            "/output",
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set.",
            False,
        ),
        (
            "GRCh38",
            "GENE",
            None,
            "--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set.",
            False,
        ),
        (
            None,
            None,
            None,
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set.--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set.",
            True,
        ),
    ],
)
def test_validate_variant_args(
    monkeypatch, vcf_build, gene_col, persist_path, expected_error, warns
):
    parser = mock.Mock()
    warn = mock.Mock()
    monkeypatch.setattr(utilities.rich_cli, "warn", warn)

    utilities.validate_variant_args(parser, vcf_build, gene_col, persist_path)

    if expected_error is None:
        parser.error.assert_not_called()
    else:
        parser.error.assert_called_once_with(expected_error)
    if warns:
        warn.assert_called_once()
    else:
        warn.assert_not_called()


@pytest.mark.parametrize(
    "file_path, should_download, expected_path, copies",
    [
        ("input/sample.vcf", True, "input/sample.vcf", False),
        ("input/sample.vcf", False, "input/sample.vcf", False),
        ("s3://bucket/nested/sample.vcf", True, "/downloads/sample.vcf", True),
        ("s3://bucket/nested/sample.vcf", False, "/downloads/sample.vcf", False),
    ],
)
def test_download_file_from_s3(
    monkeypatch, file_path, should_download, expected_path, copies
):
    copy = mock.Mock()
    monkeypatch.setattr(utilities.cfs.FsPath, "copy", copy)

    result = utilities.download_file_from_s3(file_path, "/downloads", should_download)

    assert result == expected_path
    if copies:
        copy.assert_called_once()
        assert str(copy.call_args.args[0]) == expected_path
    else:
        copy.assert_not_called()


def test_get_genomics_configuration_reads_env(monkeypatch):
    for name, value in GENOMICS_ENV.items():
        monkeypatch.setenv(name, value)

    config = utilities.get_genomics_configuration()
    assert config.mapping_bucket == "mapping-bucket"
    assert config.default_vcf_build == "GRCh38"
    assert config.default_persist_path == "s3://output-bucket/delta"


def test_get_genomics_configuration_raises_with_bad_var(monkeypatch):
    monkeypatch.setattr(utilities.os, "environ", {"MAPPING_BUCKET": 123})

    with pytest.raises(SystemExit):
        utilities.get_genomics_configuration()


def test_get_genomics_configuration_defaults_none():
    config = utilities.get_genomics_configuration()
    assert not config.mapping_bucket
    assert not config.default_vcf_build
    assert not config.default_persist_path


@pytest.mark.parametrize(
    "file_path, expected_file_name",
    [
        ("sample.vcf", "sample"),
        ("test_data/test_integration.vcf", "test_integration"),
        ("/test_data/test_integration.vcf", "test_integration"),
        ("s3://test_data/test_integration.vcf", "test_integration"),
    ],
)
def test_get_file_name(file_path, expected_file_name):
    actual_file_name = utilities.get_file_name(file_path)

    assert actual_file_name == expected_file_name


@pytest.mark.parametrize(
    "input_path, expected_result",
    [
        ("/genomics-etl/test1.vcf", "/genomics-etl/test1.vcf"),
        ("s3://tmp/genomics-etl/test2.vcf", "genomics-etl/test2.vcf"),
    ],
)
def test_get_vcf_id(input_path, expected_result):
    actual_result = utilities.get_vcf_id(input_path)
    assert actual_result == expected_result


@pytest.mark.parametrize(
    "file_path, persist_path, expected_result",
    [
        ("", "/tmp/in", ""),
        ("test_data/sample.vcf", "/tmp/in", "test_data/sample.vcf"),
        ("s3://test_data/sample.vcf", "/tmp/in", "/tmp/in/sample.vcf"),
    ],
)
def test_get_local_path(file_path, persist_path, expected_result):
    actual_result = utilities.get_local_path(file_path, persist_path)
    assert actual_result == expected_result
