import os
import pathlib
import shutil
import uuid
from collections import abc

import deltalake
from pyarrow import RecordBatchReader, Table, dataset, parquet

from shared import data_types

root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
PersistFn = abc.Callable[[data_types.PADataType, str, str], None]


def create_pyarrow_table(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    schema = rows.schema()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        return Table.from_pylist(rows.data, schema=schema)
    else:
        return Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )


def write_to_local_pq(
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


def clear_local_pq(tables: list[data_types.PADataType]) -> None:
    for table in tables:
        shutil.rmtree(pathlib.Path(root) / table.table_name(), ignore_errors=True)


def write_delta_table(
    staging_dir: pathlib.Path,
    table_uri: str,
    vcf_id: str,
    column_name: str | None,
    partition_by: list[str] | None = None,
    storage_options=None,
    merge_keys: list[str] | None = None,
):
    staged = dataset.dataset(staging_dir, format="parquet")
    reader = RecordBatchReader.from_batches(staged.schema, staged.to_batches())
    writer_properties = deltalake.WriterProperties(
        compression="ZSTD",
        compression_level=3,
        max_row_group_size=65_536,
    )
    if not deltalake.DeltaTable.is_deltatable(
        table_uri, storage_options=storage_options
    ):
        deltalake.write_deltalake(
            table_uri,
            reader,
            partition_by=partition_by,
            writer_properties=writer_properties,
            storage_options=storage_options,
        )
    elif merge_keys:
        predicate = " AND ".join(f"t.{col} = s.{col}" for col in merge_keys)
        (
            deltalake.DeltaTable(table_uri, storage_options=storage_options)
            .merge(
                reader,
                predicate=predicate,
                source_alias="s",
                target_alias="t",
                writer_properties=writer_properties,
            )
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .execute()
        )
    elif column_name is None:
        deltalake.write_deltalake(
            table_uri,
            reader,
            mode="append",
            partition_by=partition_by,
            writer_properties=writer_properties,
            storage_options=storage_options,
        )
    else:
        deltalake.write_deltalake(
            table_uri,
            reader,
            mode="overwrite",
            predicate=f"{column_name} = '{vcf_id}'",
            partition_by=partition_by,
            writer_properties=writer_properties,
            storage_options=storage_options,
        )


def write_rows_to_delta(
    rows: data_types.PADataType,
    table_root: str,
    key_columns: list[str],
    storage_options=None,
):
    if len(rows) == 0:
        return
    arrow_table = create_pyarrow_table(rows, "", "")
    table_uri = f"{table_root.rstrip('/')}/{rows.table_name()}"
    if not deltalake.DeltaTable.is_deltatable(
        table_uri, storage_options=storage_options
    ):
        deltalake.write_deltalake(
            table_uri,
            arrow_table,
            partition_by=rows.partition_by() or None,
            storage_options=storage_options,
        )
        return
    predicate = " AND ".join(f"t.{col} = s.{col}" for col in key_columns)
    (
        deltalake.DeltaTable(table_uri, storage_options=storage_options)
        .merge(arrow_table, predicate=predicate, source_alias="s", target_alias="t")
        .when_not_matched_insert_all()
        .execute()
    )
