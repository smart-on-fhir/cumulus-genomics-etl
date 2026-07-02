sql_templates: dict[str, str] = {
    "annotation": """
CREATE EXTERNAL TABLE `{}__annotation`(
  `key` string,
  `val_str` string,
  `val_num` double,
  `val_arr_str` array<string>,
  `val_arr_num` array<double>,
  `vrs_id` string
)
STORED AS PARQUET
LOCATION '{}/annotation/';
    """,
    "annotation_info": """
CREATE EXTERNAL TABLE {}__annotation_info (
    key STRING,
    number STRING,
    number_long STRING,
    val_type STRING,
    description STRING
)
STORED AS PARQUET
LOCATION '{}/annotation_info/';
    """,
    "sample": """
CREATE EXTERNAL TABLE {}__sample (
    resourceType STRING,
    identifier ARRAY<STRUCT<`system`: STRING, `value`:  BINARY>>,
    status STRING,
    subject STRUCT<id: STRING, display: STRING, `type`: STRING, reference: STRING>,
    note STRING,
    receivedTime STRING
)
STORED AS PARQUET
LOCATION '{}/sample/';
    """,
    "sample_variant": """
CREATE EXTERNAL TABLE {}__sample_variant (
    vrs_id STRING,
    allele_1 INT,
    allele_2 INT,
    sample_id STRING
)
STORED AS PARQUET
LOCATION '{}/sample_variant/';
    """,
    "variant": """
CREATE EXTERNAL TABLE {}__variant (
    chrom STRING,
    start INT,
    ref STRING,
    allele ARRAY<STRING>,
    vrs_id STRING
)
STORED AS PARQUET
LOCATION '{}/variant/';
    """,
    "vcf": """
CREATE EXTERNAL TABLE {}__vcf (
    file_name   STRING,
    date_parsed DATE,
    build       STRING,
    sample_ids  ARRAY<STRING>
)
STORED AS PARQUET
LOCATION '{}/vcf/';
    """,
}
