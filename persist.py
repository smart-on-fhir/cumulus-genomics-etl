import io
import logging
import os.path
from datetime import datetime

import pyarrow as pa
import pyarrow.parquet as pq

from data_types import AthenaTableRow

logger = logging.getLogger()
logger.setLevel("INFO")

class Database:
    """
    Writes each incoming batch of rows to a new Parquet file in S3.
    Iceberg table automatically tracks these files.
    """

    def __init__(self, bucket: str, s3, file_system_prefix: str):
        self.bucket = bucket
        self.s3 = s3
        self.file_system_prefix = file_system_prefix

    def write_to_s3(self, rows: list[AthenaTableRow]):
        if len(rows) == 0:
            logger.info('No rows persisted')
            return
        key = self._construct_s3_key(rows[0].table_name())
        table = self._create_pq_table(rows)

        logging.info('Writing rows to byte buffer')
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        buffer.seek(0)

        logger.info(f'Writing {len(rows)} to s3://{self.bucket}/{key}')
        self.s3.upload_fileobj(buffer, self.bucket, key)

    def write_to_fs(self, rows: list[AthenaTableRow]) -> str:
        if len(rows) == 0:
            return
        os.makedirs(os.path.join(self.file_system_prefix, rows[0].table_name()), exist_ok=True)
        path = self._construct_fs_path(rows[0].table_name())
        table = self._create_pq_table(rows)
        pq.write_table(table, path)
        return path

    def _create_pq_table(self, rows: list[AthenaTableRow]):
        rows: list[dict] = [row.dict() for row in rows]
        table = pa.Table.from_pylist(rows)
        return table

    def _construct_fs_path(self, table: str) -> str:
        return os.path.join(self.file_system_prefix, table, f'{datetime.now().isoformat()}.parquet')

    def _construct_s3_key(self, table: str) -> str:
        return f'{table}/{datetime.now().isoformat()}.parquet'