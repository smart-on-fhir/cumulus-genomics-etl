# VCF Export

This is the infrastructure for exporting genomic data from its storage in AWS.

## Usage

1. Create a query that creates a table that characterizes the vrs_ids you want to capture. 
The table should be named `<data_request_id>_involved_vrs_ids`, where `data_request_id` is
a unique identifier for this request. The request should be stored in S3 in
`s3://<athena_bucket_name>/data_request/<data_request_id>/vrs_ids/` where `athena_bucket_name`
is the current storage bucket for the rest of your parsed genomic data.

Example:

```sql
CREATE TABLE <data_request_id>_involved_vrs_ids
WITH (
format = 'PARQUET',
external_location = 's3://<athena_bucket_name>/data_request/<data_request_id>/vrs_ids/'
) AS 
SELECT distinct vrs_id
FROM annotation
WHERE annotation.key = 'Gene_with_variant'
    AND contains(annotation.val_arr_str, 'BRAF')
INTERSECT
SELECT distinct vrs_id
FROM annotation
WHERE annotation.key = 'Variant_severity'
    AND contains(annotation.val_arr_str, 'MODERATE');
```

2. In AWS State Machines, run `GenomicsVCFExport` with the following payload:

```json
{
  "bucket_name": "<athena_bucket_name>",
  "data_request_name": "<data_request_id>",
  "database_name": "cumulus_genomics"
}
```

3. When execution has finished, the VCF will be uploaded to
`s3://<athena_bucket_name>/data_request/<data_request_id>/output.vcf`
