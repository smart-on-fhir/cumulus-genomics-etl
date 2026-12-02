import logging

import duckdb

from cli.hydrate_sample import sample_query
from shared import rich_cli

logger = logging.getLogger()
logger.setLevel("INFO")


def populate_athena_codes(
    file_path: str, samples: list[sample_query.SampleDatum]
) -> list[sample_query.SampleDatum]:
    mrns = [s.mrn if s.mrn else "-" for s in samples]
    rich_cli.debug(f"Reading file {file_path} into duckdb...")
    with duckdb.connect(database=":memory:") as con:
        con.execute(
            f"CREATE VIEW medical_records AS SELECT * FROM read_csv_auto('{file_path}', all_varchar=1);"
        )
        query: str = """
            SELECT 
                input_list.mrn, 
                m.anon_id
            FROM (SELECT unnest(?) AS mrn) AS input_list
            LEFT JOIN medical_records m ON input_list.mrn = m.mrn
        """
        rich_cli.debug("Executing MRN query...")
        results = con.execute(query, [mrns]).fetchall()
        rich_cli.debug("Returning mapping results")
        results = dict(results)
        for sample in samples:
            sample.athena_id = results.get(sample.mrn, "")
        return samples
