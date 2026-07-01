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

### Step 1: Prepare Deployment Artifacts

The provided script packages layer assets into the local [cloud_formation/layers](layers) directory for the SAM template

```bash
  ./build.sh
```

### Step 2: Deploy the Single SAM Template

Example using the provided example_samconfig.toml:

```bash
sam build
sam deploy --config-env dev --config-file example_samconfig.toml --guided
```
