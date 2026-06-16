import io
import logging
import os.path
import pathlib
from typing import Callable

import pyarrow as pa
import pyarrow.parquet as pq
from pyarrow import Schema
from typing_extensions import TypeAlias

from data_types import sample_variant, parsed_variant, annotation, annotation_info, vcf

logger = logging.getLogger()
logger.setLevel("INFO")

PersistFn: TypeAlias = Callable[[tuple, str, str, str], str]


class Database:
    """
    Writes each incoming batch of rows to a new Parquet file in S3.
    Iceberg table automatically tracks these files.
    """

    def __init__(self, bucket: str, s3, file_system_prefix: str):
        self.bucket = bucket
        self.s3 = s3
        self.file_system_prefix = file_system_prefix

    def write_to_s3(self, rows: tuple, table: str, range_str: str, vcf: str) -> str:
        schema = self._fetch_schema(table)
        if len(rows) == 0 or len(rows[0]) == 0 or schema is None:
            logger.info("No rows persisted")
            return ""
        logger.info(f"Writing {len(rows[0])} to table {table}")
        key = self._construct_s3_key(table, vcf, range_str)
        table = self._create_pq_table(rows, schema)

        logging.info("Writing rows to byte buffer")
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        buffer.seek(0)

        logger.info(f"Writing {len(rows)} to s3://{self.bucket}/{key}")
        self.s3.upload_fileobj(buffer, self.bucket, key)
        return key

    def write_to_fs(
        self, rows: tuple, table: str, range_str: str, vcf_file_name: str
    ) -> str:
        schema = self._fetch_schema(table)
        if len(rows) == 0 or schema is None:
            return ""
        path = self._construct_fs_path(table, vcf_file_name, range_str)
        pathlib.Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
        table = self._create_pq_table(rows, schema)
        pq.write_table(table, path)
        return path

    def _fetch_schema(self, table: str) -> Schema | None:
        if table == "sample_variant":
            return sample_variant
        elif table == "variant":
            return parsed_variant
        elif table == "annotation":
            return annotation
        elif table == "annotation_info":
            return annotation_info
        elif table == "vcf":
            return vcf
        else:
            logger.warning("Could not find schema for table")
            return None

    def _create_pq_table(self, rows: tuple, schema: Schema):
        table = pa.Table.from_arrays(arrays=rows, schema=schema)
        return table

    def _construct_fs_path(self, table: str, vcf: str, range_str: str) -> str:
        return os.path.join(
            self.file_system_prefix, self._construct_s3_key(table, vcf, range_str)
        )

    def _construct_s3_key(self, table: str, vcf: str, range_str: str) -> str:
        return f"{table}/{vcf}/{range_str}.parquet"
