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

If your VCFs do not come with VRS_ID precalculated, you need to initiate a seqrepo database to calculate them. This script can take upwards of an hour to complete

```bash
  ./vrs_src/init_local_seqrepo.sh
  # choose all builds your VCFs use. Ex: GRCh38
```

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
