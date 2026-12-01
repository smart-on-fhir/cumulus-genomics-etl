# CloudFormation Deployment Guide - Cumulus Genomics ETL Pipeline

## Overview

This repository now uses a single SAM template that combines the former infrastructure and compute stacks into one deployment:

- [template.yaml](template.yaml) - Single-stack SAM deployment for storage, messaging, IAM roles, Lambda functions, and SQS event mappings

## Prerequisites

- AWS CLI configured with appropriate credentials
- AWS SAM CLI
- Access to the AWS account where resources will be deployed
- Docker 28+


## Deployment Steps

### Step 1: Initiate SeqRepo

If your VCFs do not come with VRS_ID precalculated, you need to initiate a seqrepo database to calculate them. Reference the [preprocessing](../preprocessing/README.md) readme for more details.


### Step 2: Validate SubnetIds and SecurityGroupIds

The SAM template requires SubnetIds and SecurityGroupIds which can support Fargate task loads. `SubnetIds` must refer to subnets in the same VPC as the `SecurityGroupIds`, and the subnets must have enough
available IP addresses for the number of tasks you want to be able to run simultaneously. This template needs at least one free IP address. They will need to be able to access ECR, S3, Glue, and CloudWatch.

The `SecurityGroupIds` must refer to SecurityGroups which allow outbound TCP traffic on port 443.

You can find `Subnets` in AWS via the following commands:

```bash

# Get the list of VPCS, choose an appropriate VPC ID, vpc-GUID
aws ec2 describe-vpcs --query 'Vpcs[].[VpcId,CidrBlock,IsDefault,Tags[?Key==`Name`]|[0].Value]' --output table
 
# Get the list of subnets for the specified VPC, choose subnet IDs, subnet-GUID
aws ec2 describe-subnets --filters Name=vpc-id,Values={VPC_ID} \
  --query 'Subnets[].[SubnetId,AvailabilityZone,AvailableIpAddressCount,Tags[?Key==`Name`]|[0].Value]' \
  --output table

# Get the security group(s) for the VPC, choose Security Group sg-GUID
aws ec2 describe-security-groups --filters Name=vpc-id,Values={VPC_ID} \
  --query 'SecurityGroups[].[GroupId,GroupName,Description]' \
  --output table
```

### Step 3: Deploy the Container Image

The ECS task(s) rely on an image being available to pull that matches the [RegistryName](./template.yaml) and the name of the chosen environment. For example, if you deploy the `dev` environment and the `RegistryName` when you deploy the stack is `cumulus-genomics-etl`, it will expect to pull the image from the `cumulus-genomics-etl-dev` registry in your AWS account. 
The ARM64 build also assumes Docker has QEMU support when building on a non-ARM64 machine.
You can create this registry via the AWS console, selecting "mutable" for the image tag mutability, and `cumulus-genomics-etl-dev` as the namespace, or use a command similar to:

```sh
export AWS_PROFILE=<PROFILE_TO_UPLOAD_IMAGE>
aws ecr create-repository \
  --repository-name cumulus-genomics-etl-dev \
  --image-scanning-configuration scanOnPush=true \
  --region us-east-1
```

When the registry is created, note the `Repository URI`, which should be formatted similar to `<ACCOUNT_ID>.dkr.ecr.<ACCOUNT_REGION>.amazonaws.com/<REPOSITORY_NAMESPACE>`. You will also need the base URI from this, `<ACCOUNT_ID>.dkr.ecr.<ACCOUNT_REGION>.amazonaws.com` for docker login

After creating the registry, push a new image, `latest`. The following commands assume you
already have AWS credentials on the machine you are performing them on. 

```sh
aws ecr get-login-password --region <REGISTRY_AWS_REGION> | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<ACCOUNT_REGION>.amazonaws.com

docker build --platform linux/arm64 -f cli/Dockerfile -t cumulus-genomics-etl-dev:latest .

docker tag cumulus-genomics-etl-dev:latest <REPOSITORY_URI>:latest
docker push <REPOSITORY_URI>:latest
```



### Step 4: Deploy the Single SAM Template

Example using the provided example_samconfig.toml:

```bash
sam build
sam deploy --config-env dev --config-file example_samconfig.toml --guided
```

### Step 5: Deploy Mapping Files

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
in this directory, and you can use a command similar to the following to start the task.

```bash
aws sqs send-message \
  --queue-url "$QUEUE_URL" \
  --message-body file://sample_vcf_job.template.json
```

After sending the message to the queue, you can access the logs in various ways. If you are sure you are only running a single instance of the task, you can view the live tail for the task definition.

```sh
 aws logs tail /aws/ecs/cumulus-genomics-etl-dev --since 10m \
  --profile <AWS_PROFILE> --region <AWS_REGION>
```

Otherwise, you can get the ID for the specific task from AWS.

```sh
aws ecs list-tasks --cluster cumulus-genomics-etl-dev --desired-status RUNNING \
  --query 'taskArns[]' --output text | tr '\t' '\n' | awk -F/ '{print $NF}'

aws logs tail /aws/ecs/cumulus-genomics-etl-dev --since 10m \
  --log-stream-names genomics-etl/cumulus-genomics-etl-dev/<TASK_ID> \
  --profile <AWS_PROFILE> --region <AWS_REGION>
```