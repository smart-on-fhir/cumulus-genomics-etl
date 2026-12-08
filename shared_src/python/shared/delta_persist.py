import functools
import operator
import os
import pathlib
import uuid
from collections import abc

import deltalake
import pyarrow
from pyarrow import dataset, parquet

from shared import data_types

TARGET_FILE_SIZE_IN_BYTES = 16 * 1024**2  # 16 MiB
root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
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


def write_parquet_to_local(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    if len(rows) == 0:
        return ""
    arrow_table = create_pyarrow_table(rows, batch_id, vcf_name)
    table_dir = pathlib.Path(root) / rows.table_name()
    table_dir.mkdir(parents=True, exist_ok=True)
    path = table_dir / f"{uuid.uuid4()}.parquet"
    parquet.write_table(arrow_table, path)
    return path


def _partition_filters(
    staged: dataset.Dataset, partition_by: list[str]
) -> list[dataset.Expression]:
    """
    Builds a filter for each distinct partition value in the staged data,
    selecting just that partition's rows. No partition columns yields a
    single always-true filter.
    """
    if not partition_by:
        return [dataset.scalar(True)]
    seen = set()
    for batch in staged.to_batches(columns=partition_by):
        unique = (
            pyarrow.Table.from_batches([batch]).group_by(partition_by).aggregate([])
        )
        seen.update(zip(*(unique.column(col).to_pylist() for col in partition_by)))
    return [
        functools.reduce(
            operator.and_,
            (dataset.field(col) == value for col, value in zip(partition_by, values)),
        )
        for values in sorted(seen)
    ]


def write_parquet_to_delta(
    staging_dir: pathlib.Path,
    table_uri: str,
    partition_by: list[str] | None = None,
    storage_options=None,
):
    staged = dataset.dataset(staging_dir, format="parquet")
    writer_properties = deltalake.WriterProperties(
        compression="ZSTD",
        compression_level=3,
        max_row_group_size=65_536,
    )
    table_exists = deltalake.DeltaTable.is_deltatable(
        table_uri, storage_options=storage_options
    )
    # Append one partition at a time so only one partition's file is buffered
    # in memory; on a new table, the first append creates it
    partition_filters = _partition_filters(staged, partition_by or [])
    for i, partition_filter in enumerate(partition_filters):
        deltalake.write_deltalake(
            table_uri,
            pyarrow.RecordBatchReader.from_batches(
                staged.schema, staged.to_batches(filter=partition_filter)
            ),
            mode="append",
            partition_by=partition_by,
            target_file_size=TARGET_FILE_SIZE_IN_BYTES,
            # Table properties only need setting once, at creation
            configuration=(
                {"delta.targetFileSize": str(TARGET_FILE_SIZE_IN_BYTES)}
                if not table_exists and i == 0
                else None
            ),
            writer_properties=writer_properties,
            storage_options=storage_options,
        )


def write_rows_to_delta(
    rows: data_types.PADataType,
    table_root: str,
    storage_options=None,
):
    if len(rows) == 0:
        return
    arrow_table = create_pyarrow_table(rows, "", "")
    table_uri = f"{table_root.rstrip('/')}/{rows.table_name()}"
    # Append creates the table if it doesn't exist yet
    deltalake.write_deltalake(
        table_uri,
        arrow_table,
        mode="append",
        partition_by=rows.partition_by() or None,
        storage_options=storage_options,
    )
