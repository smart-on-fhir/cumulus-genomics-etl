import concurrent.futures
import re

import boto3
import cumulus_fhir_support as cfs
import pyarrow.parquet as pq

from shared import data_types, iceberg_persist, rich_cli

s3 = boto3.client("s3")

HEADER_TABLES = ["vcf", "annotation_info", "sample"]
VARIANT_TABLES = ["sample_variant", "variant", "annotation"]


def convert_all_tables_to_iceberg(
    tables: list[str],
    persist_path: str,
    genomics_warehouse: str,
    genomics_namespace: str,
    output_bucket: str,
) -> None:
    iceberg_persist.Database(output_bucket, s3, "/tmp/").init_glue_catalog()
    with concurrent.futures.ProcessPoolExecutor(max_workers=len(tables)) as executor:
        futures = [
            executor.submit(
                convert_to_iceberg,
                table,
                persist_path,
                genomics_warehouse,
                genomics_namespace,
                output_bucket,
            )
            for table in tables
        ]

        for future in concurrent.futures.as_completed(futures):
            future.result()


def add_to_iceberg(
    parquet_path: cfs.FsPath,
    iceberg_table,
    athena_genomics_warehouse: str,
    athena_genomics_namespace: str,
):
    rich_cli.info(
        f"Processing object {parquet_path} for warehouse={athena_genomics_warehouse}, namespace={athena_genomics_namespace}"
    )
    with iceberg_table.transaction() as transaction:
        with parquet_path.open("rb", compression=None) as f:
            arrow_table = pq.read_table(f)
        transaction.append(arrow_table)
        rich_cli.info(
            f"Processed {arrow_table.num_rows} from file {parquet_path} to table {iceberg_table.name()}"
        )


def convert_to_iceberg(
    table: str,
    parquet_path: str,
    athena_genomics_warehouse: str,
    athena_genomics_namespace: str,
    bucket,
):
    parquet_dir = cfs.FsPath(parquet_path)
    if not parquet_dir.is_dir():
        raise ValueError(f"Parquet directory does not exist: {parquet_dir}")

    db = iceberg_persist.Database(bucket, s3, "/tmp/")
    db.init_glue_catalog()
    table_meta = data_types.from_table_name(table)
    iceberg_table = db.init_s3_iceberg_table(
        table_meta.table_name(), table_meta.schema(), table_meta.partition_spec()
    )

    uuid_pattern = (
        rf"^{re.escape(table)}_"
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        r"\.parquet$"
    )

    print(f"Appending to table {table} from {parquet_dir}")
    for parquet_file in sorted(parquet_dir.ls(include_dirs=False)):
        if re.fullmatch(uuid_pattern, parquet_file.name):
            try:
                add_to_iceberg(
                    parquet_file,
                    iceberg_table,
                    athena_genomics_warehouse,
                    athena_genomics_namespace,
                )
                parquet_file.rm()
                print(f"Deleted {parquet_file}")
            except Exception as exc:
                print(f"Failed to process {parquet_file}: {exc}")
    print("Done appending to table")
