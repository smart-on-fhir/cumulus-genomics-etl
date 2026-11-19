# CloudFormation Deployment Guide - Cumulus Genomics ETL Pipeline

## Overview

This repository now uses a single SAM template that combines the former infrastructure and compute stacks into one deployment:

- [template.yaml](template.yaml) - Single-stack SAM deployment for storage, messaging, IAM roles, Lambda functions, and SQS event mappings

## Prerequisites

- AWS CLI configured with appropriate credentials
- AWS SAM CLI
- Access to the AWS account where resources will be deployed
- Docker 28+
- A pre-existing S3 bucket for packaged Lambda code and layers, if you choose to package artifacts externally

## Deployment Steps

### Step 1: Initiate SeqRepo

If your VCFs do not come with VRS_ID precalculated, you need to initiate a seqrepo database to calculate them. Reference the [preprocessing](../preprocessing/README.md) readme for more details.

### Step 2: Deploy the Single SAM Template

Example using the provided example_samconfig.toml:

```bash
sam build
sam deploy --config-env dev --config-file example_samconfig.toml --guided
```

### Step 3: Deploy Mapping Files

The ETL needs a way to associate your sample IDs with MRNs, as well as a way to associate
your MRNs with the anonymized identifiers used in Cumulus. We use two files to accomplish
this: `mrn_to_anon_id.csv.gz`, and `mrn_to_sample_id.csv`. Upload your `mrn_to_anon_id` CSV
and your mrn_to_sample_id.csv to the config bucket. Examples of both files are provided in 
`cloud_formation/cloud_config/`

```bash
aws s3 sync cloud_config <VcfDataBucketName>
```


### Starting the ECS Task

After files have been uploaded to S3, you may start the ECS Task for the content by loading a request onto the queue. There is a [sample](./sample_vcf_job.template.json)
in this directory, and you can use a command similar or you can use a command similar to:

```
aws sqs send-message \
--queue-url "$QUEUE_URL" \
--message-body '{
    "vcf_path": "s3://<vcf-bucket>/<key>.vcf.gz",
    "vcf_tbi_path": "",
    "vcf_build": "GRCh38",
    "persist_path": "/tmp/genomics-etl",
    "athena_mapping_path": "mrn_to_anon_id.csv.gz",
    "mrn_mapping_path": "mrn_to_sample_id.csv",
    "vrs_id_column": "VRS_Allele_IDs",
    "gene_column": ""
}'
```

This task is intentionally manually triggered so that a user may change variables such as the VCF build, if desired.

