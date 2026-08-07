import logging
import os.path
import pathlib
from os import path

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

s3 = boto3.client("s3")

logger = logging.getLogger()
logger.setLevel("INFO")

schema = pa.schema(
    [
        pa.field("resourceType", pa.string(), nullable=False),
        pa.field("status", pa.string(), nullable=True),
        pa.field("receivedTime", pa.string(), nullable=True),
        pa.field("note", pa.string(), nullable=True),
        pa.field(
            "subject",
            pa.struct(
                [
                    pa.field("id", pa.string(), nullable=True),
                    pa.field("display", pa.string(), nullable=True),
                    pa.field("type", pa.string(), nullable=True),
                    pa.field("reference", pa.string(), nullable=True),
                ]
            ),
            nullable=True,
        ),
        pa.field(
            "identifier",
            pa.list_(
                pa.struct(
                    [
                        pa.field("system", pa.string(), nullable=False),
                        pa.field("value", pa.string(), nullable=True),
                    ]
                )
            ),
            nullable=True,
        ),
    ]
)


def persist_samples_to_disk(rows: list[dict], output_dir: str) -> str:
    if len(rows) == 0 or schema is None:
        logger.info("No rows persisted")
        return ""
    sample_path = path.join(output_dir, "samples.csv")
    pathlib.Path(os.path.dirname(sample_path)).mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(table, sample_path)
    return sample_path


def write_samples_to_s3(local_path: str, bucket: str, vcf: str, batch_num: int):
    key = f"sample/{vcf}/{batch_num}.parquet"
    logger.info(f"Writing to s3://{bucket}/{key}")
    s3.upload_file(local_path, bucket, key)
