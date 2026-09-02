import os
import pathlib
import uuid

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from pyiceberg.io import pyarrow as ice_pa

from shared import constants, data_types

s3 = boto3.client("s3")
root = os.environ.get("LOCAL_PQ_DIR", "/tmp")
bucket = os.environ.get("ATHENA_GENOMICS_BUCKET", "")


def uuid_gen() -> str:
    return str(uuid.uuid4())


def write_to_local_pq(rows: data_types.PADataType, vcf_name: str, batch_id: str):
    if len(rows) == 0:
        return
    schema = ice_pa.schema_to_pyarrow(rows.schema())
    if isinstance(rows, data_types.SchemaBackedDataDict):
        arrow_table = pa.Table.from_pylist(rows.data, schema=schema)
    else:
        arrow_table = pa.Table.from_arrays(
            arrays=rows.to_tuple(vcf_name, batch_id), schema=schema
        )
    path = pathlib.Path(root) / f"{rows.table_name()}_{uuid_gen()}.parquet"
    pq.write_table(arrow_table, path)


def write_to_s3_pq(rows: data_types.PADataType, vcf_name: str, batch_id: str):
    if len(rows) == 0:
        return
    schema = ice_pa.schema_to_pyarrow(rows.schema())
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
