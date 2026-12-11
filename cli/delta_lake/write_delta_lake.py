from shared import constants, delta_persist, rich_cli

HEADER_TABLES = ["vcf", "annotation_info", "sample"]
VARIANT_TABLES = ["sample_variant", "variant", "annotation"]


def minimized_all_tables(
    tables: list[str],
    persist_path: str,
) -> None:
    """
    Iterates through the list of tables provided, and compacts the small files
    written per batch. Works for both local and remote persist_path locations.

    Args:
        tables: the list of tables to traverse.
        persist_path: the path containing the delta lake tables.
    """
    for table in tables:
        table_name = f"{constants.GENOMICS_DB_PREFIX}{table}"
        uri = f"{persist_path.rstrip('/')}/{table_name}"
        if not delta_persist.minimize_parquet_files(uri):
            rich_cli.warn(f"No data found for table {table_name}, it will be skipped.")
            continue
        rich_cli.info(f"Compacted {table_name} at {uri}")
