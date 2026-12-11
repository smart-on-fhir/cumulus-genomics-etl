from collections import abc

import deltalake
import pyarrow

from shared import data_types

TARGET_FILE_SIZE_IN_BYTES = 64 * 1024**2  # 64 MiB
PersistFn = abc.Callable[[data_types.PADataType, str, str], None]


def create_pyarrow_table(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    schema = rows.schema()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        return pyarrow.Table.from_pylist(rows.data, schema=schema)
    else:
        return pyarrow.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )


def write_batch_to_delta(
    root: str, rows: data_types.PADataType, batch_id: str, vcf_name: str
):
    """A PersistFn that appends each batch to its delta table under root."""
    write_rows_to_delta(rows, root, batch_id=batch_id, vcf_name=vcf_name)


def create_table_if_missing(
    rows: data_types.PADataType, table_root: str, storage_options=None
):
    """
    Create deltalake table if it does not exist.

    Args:
        rows: PADataType to use to derive the schema for the table.
        table_root: root path to the deltalake table.
        storage_options: AWS storage overrides, if provided.
    """
    deltalake.DeltaTable.create(
        f"{table_root.rstrip('/')}/{rows.table_name()}",
        schema=rows.schema(),
        mode="ignore",
        partition_by=rows.partition_by() or None,
        storage_options=storage_options,
    )


def minimize_parquet_files(table_uri: str, storage_options=None) -> bool:
    """
    The per-batch parquet files can be pretty small. Compact the delta table.

    Args:
        table_uri: The uri of the table to compact.
        storage_options: configuration overrides for the storage accouunt.

    Returns:
        False if there is no delta table at table_uri.
    """
    if not deltalake.DeltaTable.is_deltatable(
        table_uri, storage_options=storage_options
    ):
        return False
    deltalake.DeltaTable(table_uri, storage_options=storage_options).optimize.compact(
        target_size=TARGET_FILE_SIZE_IN_BYTES
    )
    return True


def write_rows_to_delta(
    rows: data_types.PADataType,
    table_root: str,
    storage_options=None,
    batch_id: str = "",
    vcf_name: str = "",
):
    if len(rows) == 0:
        return
    arrow_table = create_pyarrow_table(rows, batch_id, vcf_name)
    table_uri = f"{table_root.rstrip('/')}/{rows.table_name()}"
    deltalake.write_deltalake(
        table_uri,
        arrow_table,
        mode="append",
        partition_by=rows.partition_by() or None,
        storage_options=storage_options,
    )
