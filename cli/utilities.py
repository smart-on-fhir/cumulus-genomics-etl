import argparse
import contextlib
import os
import pathlib
import shutil
import sys
import tempfile
import urllib.parse

import cumulus_fhir_support as cfs
import pydantic

from shared import rich_cli


class GenomicsConfiguration(pydantic.BaseModel):
    output_bucket: str | None = pydantic.Field(None, alias="ATHENA_OUTPUT_BUCKET")
    warehouse: str | None = pydantic.Field(None, alias="ATHENA_GENOMICS_WAREHOUSE")
    namespace: str | None = pydantic.Field(None, alias="ATHENA_GENOMICS_NAMESPACE")
    mapping_bucket: str | None = pydantic.Field(None, alias="MAPPING_BUCKET")
    athena_mapping_path: str | None = pydantic.Field(
        None, alias="ATHENA_MAPPING_CSV_PATH"
    )
    mrn_mapping_path: str | None = pydantic.Field(None, alias="MRN_MAPPING_CSV_PATH")
    default_vcf_build: str | None = pydantic.Field(None, alias="DEFAULT_VCF_BUILD")
    default_persist_path: str | None = pydantic.Field(
        None, alias="DEFAULT_PERSIST_PATH"
    )

    def validate_required_iceberg_settings(self) -> None:
        msg = ""
        if not self.output_bucket:
            msg += "Missing Athena output bucket env var (ATHENA_OUTPUT_BUCKET). \n"
        if not self.warehouse:
            msg += "Missing Athena warehouse env var (ATHENA_GENOMICS_WAREHOUSE). \n"
        if not self.namespace:
            msg += "Missing Athena namespace env var (ATHENA_GENOMICS_NAMESPACE). \n"
        if msg:
            sys.exit(
                f"--load-to-iceberg requires environment variables, but some are not available.\n {msg}"
            )


def validate_header_args(
    parser,
    vcf_build: str | None,
    mrn_mapping_path: str | None,
    athena_mapping_path: str | None,
    persist_path: str | None,
):
    error_msg = ""
    if not athena_mapping_path:
        error_msg += "--athena-mapping-path is required and there was no env (ATHENA_MAPPING_CSV_PATH) set."
    if not mrn_mapping_path:
        error_msg += "--mrn-mapping-path is required and there was no env (MRN_MAPPING_CSV_PATH) set."
    if not vcf_build:
        error_msg += (
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set."
        )
    if not persist_path:
        error_msg += "--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set."

    if error_msg:
        parser.error(error_msg)


def validate_variant_args(
    parser,
    vcf_build: str | None,
    gene_col: str | None,
    persist_path: str | None,
):
    error_msg = ""
    if not vcf_build:
        error_msg += (
            "--vcf-build is required and there was no env (DEFAULT_VCF_BUILD) set."
        )
    if not persist_path:
        error_msg += "--persist-path is required and there was no env (DEFAULT_PERSIST_PATH) set."

    if not gene_col:
        rich_cli.warn("Gene column unspecified. Queries by gene will not be supported.")

    if error_msg:
        parser.error(error_msg)


def get_genomics_configuration() -> GenomicsConfiguration:
    try:
        return GenomicsConfiguration.model_validate(os.environ)
    except pydantic.ValidationError as e:
        sys.exit(f"Could not retrieve expected environment variables due to {e}")


@contextlib.contextmanager
def download_dir(download_path: str | None = None):
    if download_path is not None:
        yield download_path
        return
    path = tempfile.mkdtemp(prefix="genomics-etl-input-")
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def get_file_name(file_path: str) -> str:
    return file_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def get_persist_path(persist_path: str, vcf_path: str):
    persist_path = str(pathlib.Path(persist_path) / get_file_name(vcf_path))
    os.makedirs(persist_path, exist_ok=True)
    return persist_path


def get_vcf_id(vcf_path: str) -> str:
    """
    Get the ID a VCF is stored under in every table.

    Args:
        vcf_path: the VCF path as given to the CLI, before any download.

    Returns:
        The S3 key for a VCF in S3, otherwise the path as given.
    """
    if not cfs.FsPath(vcf_path).is_local:
        return urllib.parse.urlparse(vcf_path).path.lstrip("/")
    return vcf_path


def get_local_path(file_path: str, persist_path: str) -> str:
    """
    Create an equivalent local path for files originally in S3.

    Args:
        file_path: the file_path to 'convert'
        persist_path: the base path for the file.

    Returns:
        A str of the calculated local path.
    """
    if not file_path or cfs.FsPath(file_path).is_local:
        return file_path
    return os.path.join(persist_path, cfs.FsPath(file_path).name)


def download_index_file_from_s3(
    vcf_path: str,
    vcf_tbi_path: str | None,
    download_path: str,
    should_download_file: bool = True,
) -> str | None:
    if vcf_tbi_path is None:
        vcf_tbi_path = f"{vcf_path}.tbi"
        if not cfs.FsPath(vcf_tbi_path).exists():
            return None
    return download_file_from_s3(vcf_tbi_path, download_path, should_download_file)


def download_file_from_s3(
    file_path: str, download_path: str, should_download_file: bool = True
) -> str:
    source = cfs.FsPath(file_path)
    if source.is_local:
        return file_path
    local_file_path = get_local_path(file_path, download_path)
    if should_download_file:
        source.copy(cfs.FsPath(local_file_path))
    return local_file_path


def create_mapping_url(path: str, mapping_bucket: str | None) -> str:
    if mapping_bucket and cfs.FsPath(path).is_local:
        return f"s3://{mapping_bucket}/{path}"
    return path


def download_input_files_from_s3(
    download_path: str,
    athena_mapping_path: str,
    mrn_mapping_path: str,
    mapping_bucket: str,
    vcf_path: str,
    vcf_tbi_path: str,
    should_download_files: bool = True,
):
    local_vcf_path = download_file_from_s3(
        vcf_path, download_path, should_download_files
    )
    vcf_tbi_path = download_index_file_from_s3(
        vcf_path, vcf_tbi_path, download_path, should_download_files
    )

    athena_mapping_path = download_file_from_s3(
        create_mapping_url(athena_mapping_path, mapping_bucket),
        download_path,
        should_download_files,
    )
    mrn_mapping_path = download_file_from_s3(
        create_mapping_url(mrn_mapping_path, mapping_bucket),
        download_path,
        should_download_files,
    )
    return athena_mapping_path, mrn_mapping_path, local_vcf_path, vcf_tbi_path


def create_common_parser_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--vcf-path", required=True, help="Path to the VCF file.")
    parser.add_argument(
        "--persist-path",
        required=True,
        help="Directory where parquet files will be written.",
    )
    parser.add_argument(
        "--vcf-build",
        required=True,
        help="Reference build for the input VCF (for example GRCh38).",
    )
    parser.add_argument(
        "--vcf-tbi-path",
        type=lambda value: value or None,
        help="Optional path to the VCF index (.tbi). Defaults to matching the VCF path.",
    )
    parser.add_argument(
        "--log-level",
        choices=rich_cli.LOG_LEVELS,
        default="WARN",
        help="Rich CLI log level (default: WARN).",
    )
    parser.add_argument(
        "--load-to-iceberg",
        action="store_true",
        help="Include to load parsed results to Iceberg tables",
    )
