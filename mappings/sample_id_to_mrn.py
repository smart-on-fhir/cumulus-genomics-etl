import csv
import logging

from snowflake.connector.connection import CursorCls

logger = logging.getLogger()
logger.setLevel("INFO")

query = """
SELECT
    patient_uuid AS sample_id,
    patient_ide AS mrn
FROM i2b2_uuid
ORDER BY mrn;
"""

def update_sample_id_mapping(local_sample_mapping: str, cur: CursorCls, batch_size: int = 100000):
    logger.info(f'Writing fresh sample mapping to {local_sample_mapping}...')
    rows_written = 0
    try:
        cur.execute(query)
        column_names = ['sample_id', 'mrn']

        with open(local_sample_mapping, 'w', buffering=2 ** 24) as f:
            writer = csv.writer(f)
            writer.writerow(column_names)
            rows_written += 1

            while True:
                batch = cur.fetchmany(batch_size)
                if not batch:
                    break
                writer.writerows(batch)
                rows_written += len(batch)
                logger.info(f'{rows_written} rows written')
    except Exception as e:
        logger.error(f"Error in CSV export: {e}")
        raise
    logger.info(f'Done writing {rows_written} rows to CSV')