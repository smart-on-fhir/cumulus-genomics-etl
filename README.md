# Cumulus Genomics ETL

## Intro

This repo houses the logic to store and query genomic data in the Cumulus ecosystem. It consists of and ETL that ingests VCF files and stores them in S3, a REST API for querying the data, and an export system for delivering VCF excerpts to researchers.

Here's a friendly architecture diagram: 

![architecture.png](architecture.png)

Here's a ERD of the resulting database: [ERD](docs/erd.md)

## Data Requirements

We try to accept as many different VCF formats as we possibly can. Here are our requirements and recommendations:

- File formats: `vcf.gz` with a corresponding `vcf.gz.tbi`
- Required annotations:
    - `IHL_VRS`: the VRS ID for the variant. [Official documentation](https://www.ga4gh.org/product/variation-representation/)
    - If you do not have VRS annotations present in your VCFs, we have a preprocessing script that can append them for you
    [documentation](./preprocessing/README.md)
- Recommended annotations:
    - `IHL_GENE`: the gene or genes for the variant. If you don't include this, you will not be able to query for specific genes.

## Deployment

This is designed to be deployed in AWS. See [documentation](./cloud_formation/README.md)

You can also run this locally. The infrastucture is a little rough, as of 2026-09-17, but here is a quick guide:

1. Install dependencies: `uv sync`
2. Make a directory for your output parquets: `mkdir /my/path/to/future_database`
3. Parse your variants:
```shell
CHUNK_SIZE_ROWS=5000 uv run python -m cli variants \
  --vcf-path /path/to/my_vcf.vcf.gz \
  --persist-path /my/path/to/future_database \
  --vrs-id-col IHL_VRS \
  --vcf-build GRCh38 \
  --gene-col IHL_GENE \
  --log-level WARN \
  --chromosome chr1
```
- `log-level`: Optional Rich CLI output level for either command: `DEBUG`, `INFO`, `WARN`, or `ERROR`.
    Defaults to `WARN`.
- `vrs-id-col`: This is the INFO column that provides a VRS ID. If you don't have one, we have a script that
    appends that column to your VCF. See [documentation](./preprocessing/README.md)
- `gene-col`: Technically optional but highly recommended. If you don't have a gene annotation, you won't be
    able to query by gene
- `chromosome`: Completely optional. For large VCFs you will want to split runs by chromosome, or even by range.
    A range would be something like `chr1:1-9999999`
4. Parse your headers:
```shell
uv run python -m cli headers \
  --vcf-path /path/to/my_vcf.vcf.gz \
  --persist-path /my/path/to/future_database \
  --vcf-build GRCh38 \
  --athena-mapping-path /path/to/my/mrn_to_anon_id.csv \
  --mrn-mapping-path /path/to/my/mrn_to_sample_id.csv
```
- `athena-mapping-path`: Required. This maps MRNs to the identifiers you use in cumulus. If you are using this
outside of the cumulus ecosystem, I guess you could just map MRN -> MRN, or make your own identifiers.
[Example](./cloud_formation/cloud_config/mrn_to_anon_id.example.csv)
- `mrn-mapping-path`: Required. This maps sample IDs to MRNs (or any other patient identifier for that matter). 
[Example](./cloud_formation/cloud_config/mrn_to_sample_id.example.csv)
5. Upload to your Iceberg. Run this script for the following `$TABLE`s:
"sample_variant", "vcf", "sample", "variant", "annotation", "annotation_info"
```shell
export ATHENA_GENOMICS_NAMESPACE=my-database-name;
export ATHENA_OUTPUT_BUCKET=my-s3-bucket;
export ATHENA_GENOMICS_WAREHOUSE=s3://$ATHENA_GENOMICS_WAREHOUSE/warehouse;
export AWS_PROFILE=my-aws-profile-name;
uv run python -m iceberg_processor.local_s3_convert \
  --table $TABLE
  --parquet-path /my/path/to/future_database/my_vcf.vcf.gz/
```

### Local CLI with Docker

Build from the repository root (the local `preprocessing/seqrepo` data must be present):

```shell
docker build -f cli/Dockerfile -t cumulus-genomics-cli .
docker run --rm cumulus-genomics-cli --help
docker run --rm -v /path/to/input:/input:ro -v /path/to/output:/output \
  cumulus-genomics-cli variants \
  --vcf-path /input/my_vcf.vcf.gz \
  --persist-path /output \
  --vrs-id-col IHL_VRS \
  --vcf-build GRCh38 \
  --gene-col IHL_GENE
```

Use `headers` with the header flags above to parse headers and hydrate samples;
mount the mapping files as well and use their container paths. Run
`python -m cli headers --help` or `python -m cli variants --help` for command flags.
Set `CHUNK_SIZE_ROWS` in the container with `docker run -e CHUNK_SIZE_ROWS=5000 ...`
when processing large files.

## Queries

We support running count queries against the ingested data. This is very much a work in progress, but here
is the query object:

```ts
type Query = {
	vrs_id: string[],
	regions: {chromosome: string, start: number, end: number}[]
    genes: string[],
    frequency: 'rare'|'low_frequency'|'common'[],
    pathogenicity: 'pathogenic'|'likely_pathogenic'|'unknown'|'likely_benign'|'benign'[],
    annotations: {key: string, value: string[], min: number, max: number}[],
    MRNs: string[],
    sample_ids: string[],
}

```

## Renaming Identifiers

Sample IDs and MRNs can both be renamed using the `IdAlias` lambda. In practice, none of the identifiers in the underlying
database are renamed. Rather, we alias from new identifier to old. You can trigger this lambda by submitting objects to
the `AliasQueue`. Here are examples for sample_id and mrn renames:

Sample ID:
```json
{
  "sample_id": "my_original_sample_id",
  "alias": "my_new_sample_id"
}
```

MRN:
```json
{
  "mrn": "my_original_mrn",
  "alias": "my_new_mrn"
}
```

## Export

We support the export of VCF excerpts. It's important to call them excerpts. The variants and calls we produce
are correct, but we omit information normally found in a VCF like reference genome and coverage. We have to do this
because we're constructing a VCF out of multiple VCF sources that do not necessarily have identical reference
genomes or coverages.

[Technical documentation](./export/README.md)

[User documentation](./export/User_README.md)
