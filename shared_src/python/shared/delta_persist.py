import os
import pathlib
import uuid
from collections import abc

import deltalake
import pyarrow
from pyarrow import dataset, parquet

from shared import data_types

TARGET_FILE_SIZE_IN_BYTES = 64 * 1024**2  # 64 MiB
MAX_ROWS_PER_GROUP = 65_536
root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
PersistFn = abc.Callable[[data_types.PADataType, str, str], None]


def create_filter_expressions(
    staged: dataset.Dataset, partition_by: list[str]
) -> list[dataset.Expression]:
    """
    For each partition value in the staged table, return a filter expressed
    as a dataset.Expression. When there are no partition keys, return
    Expression = true.

    Args:
        staged: The staged data to filter.
        partition_by: The list of keys to partition staged by.

    Returns:
        list[dataset.Expression]: A list of filters consumable by pyarrow.
        For example, variant will return a list like
        [(Expression: chrom == "chr1"),(Expression: chrom == "chr2")... ]
    """
    if not partition_by:
        return [dataset.scalar(True)]
    staged_partitions = set()
    for batch in staged.to_batches(columns=partition_by):
        unique_partitions = (
            pyarrow.Table.from_batches([batch]).group_by(partition_by).aggregate([])
        )
        staged_partitions.update(
            zip(*(unique_partitions.column(col).to_pylist() for col in partition_by))
        )
    return [
        parquet.filters_to_expression(
            [(col, "==", value) for col, value in zip(partition_by, values)]
        )
        for values in sorted(staged_partitions)
    ]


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


def write_parquet_to_delta(
    staging_dir: pathlib.Path,
    table_uri: str,
    partition_by: list[str] | None = None,
    storage_options=None,
):
    staged = dataset.dataset(staging_dir, format="parquet")
    writer_properties = deltalake.WriterProperties(
        max_row_group_size=MAX_ROWS_PER_GROUP,
    )
    table_exists = deltalake.DeltaTable.is_deltatable(
        table_uri, storage_options=storage_options
    )
    partition_filters = create_filter_expressions(staged, partition_by or [])
    for i, partition_filter in enumerate(partition_filters):
        deltalake.write_deltalake(
            table_uri,
            pyarrow.RecordBatchReader.from_batches(
                staged.schema, staged.to_batches(filter=partition_filter)
            ),
            mode="append",
            partition_by=partition_by,
            target_file_size=TARGET_FILE_SIZE_IN_BYTES,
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
    deltalake.write_deltalake(
        table_uri,
        arrow_table,
        mode="append",
        partition_by=rows.partition_by() or None,
        storage_options=storage_options,
    )
