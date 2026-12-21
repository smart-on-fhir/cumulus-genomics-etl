# Deploying and Parsing VCFs in AWS

This guide deploys the VCF ingestion pipeline to AWS Fargate and registers its Delta tables for Athena. For local processing, see the [on-premises guide](on-prem-deploy.md).

## Preparation

Install the AWS CLI, AWS SAM CLI, and Docker 28 or later, and configure AWS credentials and a region. You need permission to create the stack and IAM roles, publish the alias Lambda image to ECR, upload files to S3, send SQS messages, and run the Glue crawler. The account and region must already have the CloudFormation export `cumulus-kms-KMSKeyArn`.

Identify your VCF's reference build, gene INFO field, and VRS ID INFO field. The VCF needs a `.tbi` index. If it lacks VRS IDs, see the [preprocessing guide](../preprocessing/README.md) for SeqRepo setup. Prepare a sample ID-to-MRN mapping CSV and a codebook JSON containing the same hex-encoded `id_salt` used by your Cumulus ETL; see the [example files](../cloud_formation/cloud_config/).

## Configure Networking

Choose private subnets and security groups in the same VPC for the Fargate tasks. The subnets need enough available IP addresses for concurrent tasks and outbound access to Docker Hub and NAT or VPC endpoints for AWS services including S3, SQS, Glue, ECS, and CloudWatch Logs. The security groups must allow outbound TCP port 443.

```bash
aws ec2 describe-vpcs --query 'Vpcs[].[VpcId,CidrBlock,IsDefault]' --output table
aws ec2 describe-subnets --filters Name=vpc-id,Values=<VPC_ID> \
  --query 'Subnets[].[SubnetId,AvailabilityZone,AvailableIpAddressCount]' --output table
aws ec2 describe-security-groups --filters Name=vpc-id,Values=<VPC_ID> \
  --query 'SecurityGroups[].[GroupId,GroupName,Description]' --output table
```

## VCF Processing Image

The task pulls the ARM64 image `docker.io/smartonfhir/cumulus-genomics-etl:latest` by default. Set the `ImageRepository` and `ImageTag` template parameters if you use another Docker Hub image. The Fargate tasks need outbound access to Docker Hub to pull it.

## Deploy the Pipeline

The [cloud-ingest template](../cloud_formation/cloud-ingest.yaml) includes the [Athena template](../cloud_formation/athena.yaml) as a nested application. Deploy it once for the full pipeline; do not separately deploy the Athena template with the same project and environment names. The stack also builds an image-based alias Lambda, so SAM needs Docker and an ECR image repository for that function.

From `cloud_formation/`, build and deploy with guided prompts:

```bash
cd cloud_formation
sam build --template-file cloud-ingest.yaml
sam deploy --guided --capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND
cd ..
```

Supply the subnet and security group IDs and choose a stack name, project, environment, image repository, and image tag. Set `TaskStorageGiB` large enough for the downloaded VCF and index. `AthenaGenomicsNamespace` controls the Glue database name, `<namespace>_<environment>`. Record the stack name for the commands below.

Existing deployments made with the former single-stack template need a resource migration plan before updating: the bucket and Glue resources change CloudFormation ownership when moved into the nested stack.

## Upload Inputs and Submit a Job

From the repository root, get the input bucket, mapping bucket, and job queue from the stack outputs:

```bash
export STACK_NAME=<your-stack-name>
export VCF_BUCKET=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='VcfDataBucketName'].OutputValue | [0]" --output text)
export MAPPING_BUCKET=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='SampleMappingBucket'].OutputValue | [0]" --output text)
export QUEUE_URL=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='VcfParsingJobUrl'].OutputValue | [0]" --output text)
```

Upload your VCF and index to the VCF bucket, and the mapping CSV and codebook to the mapping bucket:

```bash
aws s3 cp /path/to/input.vcf.gz "s3://${VCF_BUCKET}/input.vcf.gz"
aws s3 cp /path/to/input.vcf.gz.tbi "s3://${VCF_BUCKET}/input.vcf.gz.tbi"
aws s3 cp /path/to/mrn_to_sample_id.csv "s3://${MAPPING_BUCKET}/mrn_to_sample_id.csv"
aws s3 cp /path/to/codebook.json "s3://${MAPPING_BUCKET}/codebook.json"
```

Copy [sample_vcf_job.template.json](../cloud_formation/sample_vcf_job.template.json) to a job file and set the VCF S3 path, build, and INFO field names. Set `codebook_json` and `mrn_mapping_path` to the uploaded mapping bucket object keys. Leave `vcf_tbi_path` empty to use `<vcf_path>.tbi`, or provide its S3 path. Submit the completed file:

```bash
aws sqs send-message --queue-url "$QUEUE_URL" --message-body file://job.json
```

Check task logs:
```bash
export PROJECT_ENV=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query "join('-', Stacks[0].Parameters | [
        [?ParameterKey=='ProjectName'].ParameterValue | [0],
        [?ParameterKey=='Environment'].ParameterValue | [0]
    ])" \
    --output text)
aws logs tail /aws/ecs/$PROJECT_ENV --since 10m --follow
```

The stack outputs `VcfDeadLetterQueueUrl` and `VcfJobDeadLetterQueueUrl` identify the queues for failed tasks and jobs that could not start.

## Register and Query the Tables

Once processing succeeds, start the crawler and wait for it to return to `READY`. Check its last run for errors before querying.

```bash
export CRAWLER=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='GenomicsEtlCrawlerName'].OutputValue | [0]" --output text)
aws glue start-crawler --name "$CRAWLER"
aws glue get-crawler --name "$CRAWLER" --query 'Crawler.State' --output text
```

Select the database named by the stack's `AthenaGenomicsEnvNamespace` output in Athena to query the registered tables.
