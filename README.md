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
2. Parse your variants:
```shell
CHUNK_SIZE_ROWS=5000 uv run python -m cli variants \
  --vcf-path /path/to/my_vcf.vcf.gz \
  --persist-path /my/path/to/future_database/delta \
  --vrs-id-col IHL_VRS \
  --vcf-build GRCh38 \
  --gene-col IHL_GENE \
  --log-level WARN \
  --max-core-count 4
```
- `log-level`: Optional Rich CLI output level for either command: `DEBUG`, `INFO`, `WARN`, or `ERROR`.
    Defaults to `WARN`.
- `vrs-id-col`: This is the INFO column that provides a VRS ID. If you don't have one, we have a script that
    appends that column to your VCF. See [documentation](./preprocessing/README.md)
- `gene-col`: Technically optional but highly recommended. If you don't have a gene annotation, you won't be
    able to query by gene
- `max-core-count`: Optional, directly correlates to the number of workers which run in parallel to parse variants.
The default value is `os.cpu_count()` or `8`.
3. Parse your headers:
```shell
uv run python -m cli headers \
  --vcf-path /path/to/my_vcf.vcf.gz \
  --persist-path /my/path/to/future_database/delta \
  --vcf-build GRCh38 \
  --codebook-json /path/to/my/codebook.json \
  --mrn-mapping-path /path/to/my/mrn_to_sample_id.csv
```
- `codebook-json`: Required. The JSON codebook contains a hex-encoded `id_salt` used to generate Cumulus patient identifiers with HMAC-SHA256. Use the same salt as your Cumulus deployment. If you're deploying this
separarely from Cumulus, you can create your own hex-encoded salt, following the pattern in the example.
[Example](./cloud_formation/cloud_config/codebook.example.json)
- `mrn-mapping-path`: Required. This maps sample IDs to MRNs (or any other patient identifier for that matter). 
[Example](./cloud_formation/cloud_config/mrn_to_sample_id.example.csv)
4. Upload your delta lake files, copying them from `/my/path/to/future_database/delta` to S3.
5. To follow the same process used in the AWS deployment, [Create a Glue crawler](https://docs.aws.amazon.com/glue/latest/dg/tutorial-add-crawler.html). If your S3 bucket is `s3://my/path/to/future_database/delta`, the glue crawler should search for files in these locations:
    - s3://my/path/to/future_database/delta/genomics__sample/
    - s3://my/path/to/future_database/delta/genomics__sample_alias/
    - s3://my/path/to/future_database/delta/genomics__mrn_alias/
    - s3://my/path/to/future_database/delta/genomics__annotation/
    - s3://my/path/to/future_database/delta/genomics__annotation_info/
    - s3://my/path/to/future_database/delta/genomics__variant/
    - s3://my/path/to/future_database/delta/genomics__vcf/
    - s3://my/path/to/future_database/delta/genomics__sample_variant/
6. Run the crawler.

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
Pass `--no-progress-bars` to any ETL command to emit progress as `completed/total`
log lines instead of live progress bars, for example when running in ECS.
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
