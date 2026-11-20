import argparse

import pytest

from cli import utilities

GENOMICS_ENV = {
    "ATHENA_OUTPUT_BUCKET": "output-bucket",
    "ATHENA_GENOMICS_WAREHOUSE": "s3://output-bucket/warehouse",
    "ATHENA_GENOMICS_NAMESPACE": "default",
    "MAPPING_BUCKET": "mapping-bucket",
    "ATHENA_MAPPING_CSV_PATH": "mrn_to_anon_id.csv.gz",
    "MRN_MAPPING_CSV_PATH": "mrn_to_sample_id.csv",
    "DEFAULT_VCF_BUILD": "GRCh38",
    "DEFAULT_PERSIST_PATH": "/tmp/genomics-etl",
}


@pytest.fixture(autouse=True)
def reset_genomics_env(monkeypatch):
    for name in GENOMICS_ENV:
        monkeypatch.delenv(name, raising=False)


def test_get_genomics_configuration_reads_env(monkeypatch):
    for name, value in GENOMICS_ENV.items():
        monkeypatch.setenv(name, value)

    config = utilities.get_genomics_configuration()
    assert config.output_bucket == "output-bucket"
    assert config.warehouse == "s3://output-bucket/warehouse"
    assert config.namespace == "default"
    assert config.mapping_bucket == "mapping-bucket"
    assert config.athena_mapping_path == "mrn_to_anon_id.csv.gz"
    assert config.mrn_mapping_path == "mrn_to_sample_id.csv"
    assert config.default_vcf_build == "GRCh38"
    assert config.default_persist_path == "/tmp/genomics-etl"


def test_get_genomics_configuration_raises_with_bad_var(monkeypatch):
    monkeypatch.setattr(utilities.os, "environ", {"ATHENA_OUTPUT_BUCKET": 123})

    with pytest.raises(SystemExit) as exc:
        utilities.get_genomics_configuration()


def test_get_genomics_configuration_defaults_none():
    config = utilities.get_genomics_configuration()
    assert not config.output_bucket
    assert not config.warehouse
    assert not config.namespace
    assert not config.mapping_bucket
    assert not config.athena_mapping_path
    assert not config.mrn_mapping_path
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
    "persist_path, vcf_path, expected_persist_path",
    [
        ("/tmp/genomics-etl", "sample.vcf", "/tmp/genomics-etl/sample"),
        ("/tmp/genomics-etl/", "sample.vcf", "/tmp/genomics-etl/sample"),
        ("local_output", "sample.vcf", "local_output/sample"),
    ],
)
def test_get_persist_path(persist_path, vcf_path, expected_persist_path):
    actual_persist_path = utilities.get_persist_path(persist_path, vcf_path)

    assert actual_persist_path == expected_persist_path


def test_is_file_in_s3_raises_on_non_s3_url():
    with pytest.raises(SystemExit):
        utilities.is_file_in_s3("http://example.com")


@pytest.mark.parametrize(
    "input_path, expected_result",
    [
        ("/tmp/genomics-etl", False),
        ("s3://tmp/genomics-etl/", True),
    ],
)
def test_is_file_in_s3_returns_successful(input_path, expected_result):
    actual_result = utilities.is_file_in_s3(input_path)
    assert actual_result == expected_result


def test_get_bucket_and_key_from_filepath():
    filepath = "s3://test_bucket/foo/test.txt"
    bucket, key = utilities.get_bucket_and_key_from_filepath(filepath)

    assert bucket == "test_bucket"
    assert key == "foo/test.txt"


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


def test_create_common_parser_args():
    parser = argparse.ArgumentParser(description="Test parser")
    utilities.create_common_parser_args(parser)

    destinations = {action.dest for action in parser._actions} - {"help"}
    assert destinations == {
        "vcf_path",
        "persist_path",
        "vcf_build",
        "vcf_tbi_path",
        "log_level",
        "load_to_iceberg",
    }
