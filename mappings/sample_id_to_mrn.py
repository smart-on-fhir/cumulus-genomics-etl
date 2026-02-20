import csv
import logging

from snowflake.connector.connection import CursorCls

logger = logging.getLogger()
logger.setLevel("INFO")

query = """
WITH filtered_codes AS (
    SELECT start_date, patient_uuid
    FROM I2B2_UUID ids
        LEFT JOIN protocol_observation_fact_sv obs ON obs.patient_num = ids.patient_num
    WHERE
        STARTSWITH(CONCEPT_CD, 'SPECIMENS:NA.DNA')
        AND START_DATE > '1900-01-01'
)
SELECT
    ids.patient_uuid as sample_id,
    ids.patient_ide as mrn,
    COALESCE(TO_VARCHAR(MAX(start_date), 'YYYY-MM-DD"T"HH24:MI:SS'), 'UNKNOWN') AS date_received
FROM I2B2_UUID ids
    LEFT JOIN filtered_codes ON ids.patient_uuid = filtered_codes.patient_uuid
GROUP BY sample_id, mrn
"""


def update_sample_id_mapping(
    local_sample_mapping: str, cur: CursorCls, batch_size: int = 100000
):
    logger.info(f"Writing fresh sample mapping to {local_sample_mapping}...")
    rows_written = 0
    try:
        cur.execute(query)
        column_names = ["sample_id", "mrn", "date_received"]

        with open(local_sample_mapping, "w", buffering=2**24) as f:
            writer = csv.writer(f)
            writer.writerow(column_names)
            rows_written += 1

            while True:
                batch = cur.fetchmany(batch_size)
                if not batch:
                    break
                writer.writerows(batch)
                rows_written += len(batch)
                logger.info(f"{rows_written} rows written")
    except Exception as e:
        logger.error(f"Error in CSV export: {e}")
        raise
    logger.info(f"Done writing {rows_written} rows to CSV")
