import logging

import duckdb

logger = logging.getLogger()
logger.setLevel("INFO")

def get_athena_codes(file_path: str, mrns: list[str]) -> dict[str, str]:
    logger.info(f'Reading file {file_path} into duckdb...')
    with duckdb.connect(database=':memory:') as con:
        con.execute(f"CREATE VIEW medical_records AS SELECT * FROM read_csv_auto('{file_path}', all_varchar=1);")
        query: str = '''
            SELECT 
                input_list.mrn_val, 
                m.anon_id
            FROM (SELECT unnest(?) AS mrn_val) AS input_list
            LEFT JOIN 'medical_records' m ON input_list.mrn_val = m.mrn
        '''
        logger.info('Executing MRN query...')
        results = con.execute(query, [mrns]).fetchall()
        logger.info('Returning mapping results')
        return dict(results)
