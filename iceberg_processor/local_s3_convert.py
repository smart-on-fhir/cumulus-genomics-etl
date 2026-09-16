import argparse
import os
import pathlib
import re

import boto3
import pyarrow.parquet as pq

from shared import data_types, iceberg_persist

s3 = boto3.client("s3")

TABLES = ["sample_variant", "vcf", "sample", "variant", "annotation", "annotation_info"]

athena_genomics_warehouse = os.environ.get("ATHENA_GENOMICS_WAREHOUSE")
athena_genomics_namespace = os.environ.get("ATHENA_GENOMICS_NAMESPACE")
bucket = os.environ.get("ATHENA_OUTPUT_BUCKET")


def add_to_iceberg(parquet_path: str, iceberg_table):
    print(
        f"Processing object {parquet_path} for warehouse={athena_genomics_warehouse}, namespace={athena_genomics_namespace}"
    )
    arrow_table = pq.read_table(pathlib.Path(parquet_path))
    iceberg_table.append(arrow_table)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Load local parquet files into Iceberg."
    )
    parser.add_argument(
        "--table",
        required=True,
        choices=TABLES,
        help="Target table name to append parquet data into.",
    )
    parser.add_argument(
        "--parquet-path",
        required=True,
        help="Path to the directory containing parquet files.",
    )
    return parser


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()

    print(f"{bucket=}, {athena_genomics_warehouse=}, {athena_genomics_namespace}")
    if not bucket or not athena_genomics_warehouse or not athena_genomics_namespace:
        raise ValueError(
            "ATHENA_OUTPUT_BUCKET, ATHENA_GENOMICS_WAREHOUSE, and ATHENA_GENOMICS_NAMESPACE environment variables must be set."
        )

    parquet_dir = pathlib.Path(args.parquet_path)
    if not parquet_dir.exists() or not parquet_dir.is_dir():
        raise ValueError(f"Parquet directory does not exist: {parquet_dir}")

    db = iceberg_persist.Database(bucket, s3, "/tmp/")
    table = args.table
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
    for parquet_file in sorted(parquet_dir.iterdir()):
        if parquet_file.is_file() and re.fullmatch(uuid_pattern, parquet_file.name):
            try:
                add_to_iceberg(str(parquet_file), iceberg_table)
                parquet_file.unlink()
                print(f"Deleted {parquet_file}")
            except Exception as exc:
                print(f"Failed to process {parquet_file}: {exc}")
    print("Done appending to table")
