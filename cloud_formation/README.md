# CloudFormation Deployment Guide - Cumulus Genomics ETL Pipeline

## Overview

This guide explains how to deploy the two production-ready CloudFormation templates for the Cumulus Genomics ETL pipeline:

1. **Template 1: Base Infrastructure Stack** (`template-1-infrastructure.yaml`) - Provisions storage and messaging infrastructure
2. **Template 2: Compute Pipeline Stack** (`template-2-compute-pipeline.yaml`) - Provisions Lambda functions, IAM roles, and event mappings

## Prerequisites

- AWS CLI configured with appropriate credentials
- Access to the AWS account where resources will be deployed
- Pre-existing S3 bucket for code artifacts
- Docker 28+

## Deployment Steps

### Step 1: Prepare Deployment Artifacts

This script zips up code artifacts and uploads them to your code artifacts bucket
(created during prereqs). 
```bash
CUMULUS_CODE_ARTIFACTS="dev-cumulus-artifacts-671580021116" \
  AWS_ACCESS_KEY_ID="my-key" \
  AWS_SECRET_ACCESS_KEY="key-access-key" \
  AWS_SESSION_TOKEN="my-very-long-session-token" \
  ./build.sh
```

### Step 2: Deploy Template 1 (Infrastructure Stack)

__Template__: [template-1-infrastructure.yaml](template-1-infrastructure.yaml)
__Parameters__:

- `Environment`: dev/production/etc.
- `ProjectName`: Your internal identifier for this project. We used `cumulus`

### Step 3: Deploy Template 2 (Compute Pipeline Stack)

Once Template 1 is complete, deploy Template 2:

__Template__: [template-2-compute-pipeline.yaml](template-2-compute-pipeline.yaml)
__Parameters__:

- `BaseStackName`: The name of the first CFT stack.
- `Environment`: dev/production, etc. Keep consistent with template 1
- `ProjectName`: cumulus Keep this consistent with template 1
- `StagingBucketName`: Your artifact bucket (created in prereqs)

If using the `build.sh` script in step 1, the remaining parameters will be constant:
- `DispatchLambdaSourceKey`: `lambdas/dispatch.zip`
- `ParseHeadersLambdaSourceKey`: `lambdas/parse_headers.zip`
- `ParseVariantsLambdaSourceKey`: `lambdas/parse_variants.zip`
- `HydrateSampleLambdaSourceKey`: `lambdas/hydrate_sample.zip`
- `ExportLambdaSourceKey`: `lambdas/export.zip`
- `LambdaLayerCyvcf2SourceKey`: `layers/cyvcf2_layer.zip`
- `LambdaLayerDuckDBSourceKey`: `layers/duckdb.zip`
- `LambdaLayerPyarrowSourceKey`: `layers/pyarrow_layer.zip`
- `LambdaLayerTypingExtensionsSourceKey`: `layers/typing-extensions.zip`
