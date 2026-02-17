import os
import pathlib

import snowflake.connector

from sample_id_to_mrn import update_sample_id_mapping

'''

'''
def connect_to_snowflake():
    account = 'ita05443.us-east-1'
    host='ita05443.us-east-1.snowflakecomputing.com'
    user = 'SVC_IRBP00000159_RA'
    path = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")
    warehouse = 'RESEARCH_COMPUTING_WH'
    database = 'I2B2_PROD'
    schema = 'EDW'
    role = 'ra_i2b2_protocol_role'

    return snowflake.connector.connect(
        host=host,
        user=user,
        private_key_file='/home/luke/.ssh/rsa_key.p8',
        account=account,
        warehouse=warehouse,
        database=database,
        schema=schema,
        role=role,
        port=443
    )

if __name__ == '__main__':
    pathlib.Path('/tmp/snowflake/').mkdir(parents=True, exist_ok=True)
    conn = connect_to_snowflake()
    update_sample_id_mapping('/tmp/snowflake/mapping.csv', conn.cursor())