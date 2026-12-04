import concurrent.futures
import pathlib
import shutil

from cli import utilities
from shared import constants, data_types, delta_persist, rich_cli

HEADER_TABLES = ["vcf", "annotation_info", "sample"]
VARIANT_TABLES = ["sample_variant", "variant", "annotation"]


def upload_all_tables(
    tables: list[str],
    staging_path: str,
    persist_path: str,
    vcf_id: str,
) -> None:
    for table in tables:
        upload_table(table, staging_path, persist_path, vcf_id)

    # with concurrent.futures.ProcessPoolExecutor(max_workers=3) as executor:
    #     futures = [
    #         executor.submit(
    #             upload_table,
    #             table,
    #             staging_path,
    #             persist_path,
    #             vcf_id,
    #         )
    #         for table in tables
    #     ]

    #     for future in concurrent.futures.as_completed(futures):
    #         future.result()


def upload_table(table: str, staging_path: str, persist_path: str, vcf_id: str) -> None:
    table_name = f"{constants.GENOMICS_DB_PREFIX}{table}"
    local_path = pathlib.Path(staging_path) / table_name
    if not local_path.is_dir():
        rich_cli.warn(f"No data found for table {table_name}, it will be skipped.")
        return

    uri = f"{persist_path.rstrip('/')}/{table_name}"
    table_meta = data_types.from_table_name(table)
    delta_persist.write_delta_table(
        local_path,
        uri,
        vcf_id,
        table_meta.clear_table_fields(),
        table_meta.partition_by() or None,
    )
    rich_cli.info(f"Wrote {table_name} to {uri}")
    try:
        if not utilities.is_aws():
            shutil.rmtree(local_path)
    except Exception as e:
        rich_cli.warn(
            f"Could not clean up the files at {local_path} due to error:\n{e!s}"
        )
