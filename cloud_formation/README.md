# CloudFormation Deployment Guide - Cumulus Genomics ETL Pipeline

The deployment has two templates:

- [athena.yaml](athena.yaml) creates the Athena data bucket, Glue database, crawler, and crawler role for local ingestion.
- [cloud-ingest.yaml](cloud-ingest.yaml) includes the Athena template and adds VCF processing in ECS, input buckets, queues, and an alias Lambda.

For deployment instructions, follow the [cloud ingestion guide](../docs/cloud-deploy.md) or the [on-premises ingestion guide](../docs/on-prem-deploy.md).
