import logging
import os.path
from collections import abc

import pyarrow as pa
from pyiceberg import catalog, exceptions, partitioning, schema, table
from pyiceberg.catalog import glue, sql
from pyiceberg.io import pyarrow

from shared import data_types

logger = logging.getLogger()
logger.setLevel("INFO")
athena_genomics_namespace = os.environ.get("ATHENA_GENOMICS_NAMESPACE", "default")
PersistFn = abc.Callable[[data_types.SchemaBackedDataObject, str, str], None]


class Database:
    """
    Writes each incoming batch of rows to a new Parquet file in S3.
    Iceberg table automatically tracks these files.
    """

    def __init__(self, bucket: str, s3, file_system_prefix: str):
        self.bucket = bucket
        self.s3 = s3
        self.file_system_prefix = file_system_prefix
        self.iceberg_tables: dict[str, table.Table] = {}
        self.catalog: catalog.MetastoreCatalog | None = None

    def _glue_catalog_kwargs(self) -> dict[str, str]:
        kwargs: dict[str, str] = {
            "commit.retry.num-retries": "10",
            "py-io-impl": "pyiceberg.io.pyarrow.PyArrowFileIO",
        }
        if self.s3 is None:
            return kwargs

        endpoint_url = getattr(self.s3.meta, "endpoint_url", None)
        if endpoint_url:
            kwargs["s3.endpoint"] = endpoint_url

        region_name = getattr(self.s3.meta, "region_name", None)
        if region_name:
            kwargs["s3.region"] = region_name

        kwargs["s3.asynchronous"] = "false"
        return kwargs

    def clear_local_iceberg_table_for_vcf(
        self, table_data: data_types.PADataType, vcf: str
    ):
        logger.info(f"Clearing {table_data.table_name=} {vcf=}")
        table = self.init_local_iceberg_table(
            table_data.table_name(), table_data.schema(), table_data.partition_spec()
        )
        self.clear_iceberg_table_for_vcf(table, vcf, table_data.clear_table_fields())

    def clear_s3_iceberg_table_for_vcf(
        self, table_data: data_types.PADataType, vcf: str
    ):
        logger.info(f"Clearing {table_data.table_name=} {vcf=}")
        table = self.init_s3_iceberg_table(
            table_data.table_name(), table_data.schema(), table_data.partition_spec()
        )
        self.clear_iceberg_table_for_vcf(table, vcf, table_data.clear_table_fields())

    def clear_iceberg_table_for_vcf(self, ice_table: table.Table, vcf: str, field: str):
        empty_arrow_table = pa.Table.from_batches(
            [], schema=ice_table.schema().as_arrow()
        )
        ice_table.overwrite(
            empty_arrow_table,
            overwrite_filter=f"{field} = '{vcf}'",
        )

    def init_local_iceberg_table(
        self,
        table_name: str,
        arrow_schema: schema.Schema,
        partition_spec: partitioning.PartitionSpec,
    ):
        if table_name in self.iceberg_tables:
            return self.iceberg_tables[table_name]
        local_path = os.path.join(self.file_system_prefix, table_name)
        os.makedirs(local_path, exist_ok=True)
        catalog_db_path = os.path.join(local_path, "catalog.db")
        warehouse_path = os.path.join(local_path, "warehouse")
        if not self.catalog:
            self.catalog = sql.SqlCatalog(
                "local_catalog",
                uri=f"sqlite:///{catalog_db_path}",
                warehouse=f"file://{warehouse_path}",
            )
            self.catalog.create_namespace_if_not_exists(athena_genomics_namespace)

        table_identifier = f"{athena_genomics_namespace}.{table_name}"
        try:
            iceberg_table = self.catalog.load_table(table_identifier)
        except exceptions.NoSuchTableError:
            iceberg_table = self.catalog.create_table(
                identifier=table_identifier,
                schema=arrow_schema,
                partition_spec=partition_spec,
            )

        self.iceberg_tables[table_name] = iceberg_table
        return iceberg_table

    def init_s3_iceberg_table(
        self,
        table_name: str,
        arrow_schema: pa.Schema,
        partition_spec: partitioning.PartitionSpec,
    ):
        if table_name in self.iceberg_tables:
            return self.iceberg_tables[table_name]

        self.init_glue_catalog()
        table_identifier = f"{athena_genomics_namespace}.{table_name}"

        try:
            iceberg_table = self.catalog.load_table(table_identifier)
        except exceptions.NoSuchTableError:
            iceberg_table = self.catalog.create_table(
                identifier=table_identifier,
                schema=arrow_schema,
                partition_spec=partition_spec,
            )

        self.iceberg_tables[table_name] = iceberg_table
        return iceberg_table

    def init_glue_catalog(self):
        if self.catalog:
            return

        s3_warehouse_path = f"s3://{self.bucket}/warehouse"

        self.catalog = glue.GlueCatalog(
            "s3_catalog",
            warehouse=s3_warehouse_path,
            **self._glue_catalog_kwargs(),
        )
        self.catalog.create_namespace_if_not_exists(athena_genomics_namespace)

    def write_to_fs_iceberg(
        self,
        rows: data_types.PADataType,
        range_str: str,
        vcf: str,
    ):
        iceberg_table = self.init_local_iceberg_table(
            rows.table_name(), rows.schema(), rows.partition_spec()
        )
        self.write_iceberg_table(rows, range_str, vcf, iceberg_table)

    def write_to_s3_iceberg(
        self,
        rows: data_types.PADataType,
        range_str: str,
        vcf: str,
    ):
        iceberg_table = self.init_s3_iceberg_table(
            rows.table_name(), rows.schema(), rows.partition_spec()
        )
        self.write_iceberg_table(rows, range_str, vcf, iceberg_table)

    def write_iceberg_table(
        self,
        rows: data_types.PADataType,
        range_str: str,
        vcf: str,
        iceberg_table: table.Table,
    ):
        if len(rows) == 0:
            return
        table_schema = pyarrow.schema_to_pyarrow(iceberg_table.schema())
        if isinstance(rows, data_types.SchemaBackedDataDict):
            arrow_table = pa.Table.from_pylist(rows.data, schema=table_schema)
        else:
            arrow_table = pa.Table.from_arrays(
                arrays=rows.to_tuple(vcf, range_str), schema=table_schema
            )
        iceberg_table.append(arrow_table)
