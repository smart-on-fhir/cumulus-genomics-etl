import os
import pathlib

import deltalake
import pyarrow as pa

from shared import constants, data_types

root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
bucket = os.environ.get("ATHENA_OUTPUT_BUCKET", "")


def write_to_local_delta(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    if len(rows) == 0:
        return ""
    schema = rows.schema().as_arrow()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        arrow_table = pa.Table.from_pylist(rows.data, schema=schema)
    else:
        arrow_table = pa.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )
    path = pathlib.Path(root) / rows.table_name()
    deltalake.write_deltalake(path, arrow_table, mode="append")
    return path


def write_to_s3_delta(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    if len(rows) == 0:
        return ""
    schema = rows.schema().as_arrow()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        arrow_table = pa.Table.from_pylist(rows.data, schema=schema)
    else:
        arrow_table = pa.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )
    key = f"{constants.S3_STAGING_PREFIX}/{rows.table_name()}"
    deltalake.write_deltalake(f"s3://{bucket}/{key}", arrow_table, mode="append")
    return key
