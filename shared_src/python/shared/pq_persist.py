import os
import pathlib
import uuid

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from pyiceberg import schema

from shared import constants, data_types, iceberg_persist

s3 = boto3.client("s3")
root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
bucket = os.environ.get("ATHENA_OUTPUT_BUCKET", "")
iceberg_schemas: dict[str, schema.Schema] = {}


def uuid_gen() -> str:
    return str(uuid.uuid4())


def schema_from_s3_iceberg(table_meta: data_types.PADataType) -> schema.Schema:
    if table_meta.table_name() in iceberg_schemas:
        return iceberg_schemas[table_meta.table_name()]
    db = iceberg_persist.Database(bucket, s3, root)
    iceberg = db.init_s3_iceberg_table(
        table_meta.table_name(), table_meta.schema(), table_meta.partition_spec()
    )
    iceberg_schemas[table_meta.table_name()] = iceberg.schema()
    return iceberg.schema()


def schema_from_local_iceberg(table_meta: data_types.PADataType) -> schema.Schema:
    if table_meta.table_name() in iceberg_schemas:
        return iceberg_schemas[table_meta.table_name()]
    db = iceberg_persist.Database(bucket, s3, root)
    iceberg = db.init_local_iceberg_table(
        table_meta.table_name(), table_meta.schema(), table_meta.partition_spec()
    )
    iceberg_schemas[table_meta.table_name()] = iceberg.schema()
    return iceberg.schema()


def write_to_local_pq(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    if len(rows) == 0:
        return ""
    schema = schema_from_local_iceberg(rows).as_arrow()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        arrow_table = pa.Table.from_pylist(rows.data, schema=schema)
    else:
        arrow_table = pa.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )
    path = pathlib.Path(root) / f"{rows.table_name()}_{uuid_gen()}.parquet"
    pq.write_table(arrow_table, path)
    return path


def write_to_s3_pq(
    rows: data_types.PADataType,
    batch_id: str,
    vcf_name: str,
):
    if len(rows) == 0:
        return ""
    schema = schema_from_s3_iceberg(rows).as_arrow()
    if isinstance(rows, data_types.SchemaBackedDataDict):
        arrow_table = pa.Table.from_pylist(rows.data, schema=schema)
    else:
        arrow_table = pa.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )
    key = f"{constants.S3_STAGING_PREFIX}/{rows.table_name()}/{uuid_gen()}.parquet"
    buf = pa.BufferOutputStream()
    pq.write_table(arrow_table, buf)
    s3.put_object(Bucket=bucket, Key=key, Body=buf.getvalue().to_pybytes())
    return key
