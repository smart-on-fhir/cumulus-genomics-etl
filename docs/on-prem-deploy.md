# Deploying and Parsing VCFs on Prem
These are instructions on how to ingest VCFs locally, and then upload those artifacts into your production Athena database.

## Preparation

### Verify Your VCF

You need a few pieces of information from your VCF.

1. What build are you using? Try searching for `GRCh38` or `GRCh37` in the VCF

You can view the headers in a vcf with this command: `bcftools view -h input.vcf.gz | grep -E "^##(INFO|FORMAT)="`

2. What header are you using for gene names?

3. What header are you using for VRS ID?

### Set Up Your Static Files

You also need two static files:

1. A `sample_id` -> `MRN` mapping CSV. You can find an example of the required schema [here](https://github.com/smart-on-fhir/cumulus-genomics-etl/blob/main/cloud_formation/cloud_config/mrn_to_sample_id.example.csv)

2. Your salt from your Cumulus ETL codebook

## Set Up Your AWS Environment

Deploy [athena.yaml](../cloud_formation/athena.yaml) in the AWS account and region where you want to query the data. It creates the destination S3 bucket, Glue database, and crawler. The template requires an existing CloudFormation export named `cumulus-kms-KMSKeyArn` in that account and region for the crawler role.

Install the AWS CLI and `uv`, and configure AWS credentials and a region for deployment and ingestion. Your identity needs permission to deploy the stack and its IAM role, read and write the destination bucket, and run the crawler. From the repository root, run:

```bash
export AWS_PROFILE=<your-aws-profile>
export AWS_REGION=<your-aws-region>
STACK_NAME=<your-stack-name>
aws cloudformation deploy \
  --template-file cloud_formation/athena.yaml \
  --stack-name "$STACK_NAME" \
  --capabilities CAPABILITY_IAM
```

The defaults are `ProjectName=cumulus-genomics-etl`, `Environment=dev`, and `AthenaGenomicsNamespace=genomics_etl`. To change them, add `--parameter-overrides ProjectName=<name> Environment=<dev|staging|prod> AthenaGenomicsNamespace=<namespace>` to the deploy command. The Glue database is named `<namespace>_<environment>`.

The stack outputs include `AthenaGenomicsBucketName`, `AthenaGenomicsEnvNamespace` (the Glue database), and `GenomicsEtlCrawlerName`. The crawler registers Delta tables under the bucket's `delta/` prefix.

## Ingest Your VCF

Run these commands from the repository root, using the same AWS profile and region as the deployed stack. Replace the example values with your paths, VCF build, INFO field names and stack name. The VCF needs a `.tbi` index; by default the commands look for `<vcf-path>.tbi`. Supply `--vcf-tbi-path /path/to/index.tbi` to both commands if it is elsewhere. Your codebook must be a JSON file containing the same hex-encoded `id_salt` used by your Cumulus ETL; see the [example codebook](../cloud_formation/cloud_config/codebook.example.json).

```bash
export AWS_PROFILE=<your-aws-profile>
export AWS_REGION=<your-aws-region>
STACK_NAME=<your-stack-name>
BUCKET=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
--query "Stacks[0].Outputs[?OutputKey=='AthenaGenomicsBucketName'].OutputValue | [0]" \
--output text)
CRAWLER=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
--query "Stacks[0].Outputs[?OutputKey=='GenomicsEtlCrawlerName'].OutputValue | [0]" \
--output text)
PERSIST_PATH="s3://${BUCKET}/delta"
```

First, process variants and write the Delta tables directly to the deployed bucket:

```bash
uv run python -m cli variants \
--vcf-path /path/to/input.vcf.gz \
--persist-path "$PERSIST_PATH" \
--vcf-build GRCh38 \
--vrs-id-col <VRS_ID_INFO_field> \
--gene-col <gene_INFO_field>
```

`--gene-col` is optional, but omitting it limits gene-based queries. Use `--max-core-count` to limit the number of workers. If the VCF lacks VRS IDs, see the [preprocessing guide](../preprocessing/README.md).

Next, process headers and hydrate samples using the sample-to-MRN mapping and codebook:

```bash
uv run python -m cli headers \
--vcf-path /path/to/input.vcf.gz \
--persist-path "$PERSIST_PATH" \
--vcf-build GRCh38 \
--codebook-json /path/to/codebook.json \
--mrn-mapping-path /path/to/mrn_to_sample_id.csv
```

Use the same VCF path and build in both commands so the records refer to the same VCF. After both commands finish, run the crawler to register the tables in the stack's Glue database:

```bash
aws glue start-crawler --name "$CRAWLER"
aws glue get-crawler --name "$CRAWLER" --query 'Crawler.State' --output text
```

Wait for the crawler to return to `READY` and check its last run for errors in the Glue console or with `aws glue get-crawler --name "$CRAWLER"`. You can then select the database named by the `AthenaGenomicsEnvNamespace` stack output in Athena and query its registered tables.
