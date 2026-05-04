# AWS Infrastructure

This repository contains Terraform configurations for deploying an AWS infrastructure. The setup includes resources for a global primary and secondary architecture, leveraging services such as Aurora, DynamoDB, Lambda, API Gateway, S3, CloudFront, and Route 53.

## Resources

### Primary Region Resources
- **Aurora Global Primary** (`aws_db_instance`)
  - Engine: `aurora`
  - Instance Class: `db.t3.micro`
  - Storage Encrypted: `true`
  - Backup Retention Period: `7`
  - Publicly Accessible: `false`
  - Deletion Protection: `true`
  - Skip Final Snapshot: `false`
  - Auto Minor Version Upgrade: `true`

- **DynamoDB Global Primary** (`aws_dynamodb_table`)
  - Billing Mode: `PAY_PER_REQUEST`

- **Lambda Primary** (`aws_lambda_function`)
  - Runtime: `nodejs18.x`
  - Memory Size: `128`
  - Timeout: `3`

- **API Gateway Primary** (`aws_api_gateway_rest_api`)
  - Endpoint Configuration: `REGIONAL`

- **S3 Primary** (`aws_s3_bucket`)
  - Scope: `regional`
  - ACL: `private`
  - Block Public ACLs: `true`
  - Block Public Policy: `true`
  - Ignore Public ACLs: `true`
  - Restrict Public Buckets: `true`
  - SSE Algorithm: `AES256`
  - Versioning Enabled: `true`
  - Force Destroy: `false`

- **CloudFront Primary** (`aws_cloudfront_distribution`)
  - Viewer Protocol Policy: `redirect-to-https`
  - Minimum Protocol Version: `TLSv1.2_2021`

### Secondary Region Resources
- **Aurora Global Secondary** (`aws_db_instance`)
  - Engine: `aurora`
  - Instance Class: `db.t3.micro`
  - Storage Encrypted: `true`
  - Backup Retention Period: `7`
  - Publicly Accessible: `false`
  - Deletion Protection: `true`
  - Skip Final Snapshot: `false`
  - Auto Minor Version Upgrade: `true`

- **DynamoDB Global Secondary** (`aws_dynamodb_table`)
  - Billing Mode: `PAY_PER_REQUEST`

- **Lambda Secondary** (`aws_lambda_function`)
  - Runtime: `nodejs18.x`
  - Memory Size: `128`
  - Timeout: `3`

- **API Gateway Secondary** (`aws_api_gateway_rest_api`)
  - Endpoint Configuration: `REGIONAL`

- **S3 Secondary** (`aws_s3_bucket`)
  - Scope: `regional`
  - ACL: `private`
  - Block Public ACLs: `true`
  - Block Public Policy: `true`
  - Ignore Public ACLs: `true`
  - Restrict Public Buckets: `true`
  - SSE Algorithm: `AES256`
  - Versioning Enabled: `true`
  - Force Destroy: `false`

- **CloudFront Secondary** (`aws_cloudfront_distribution`)
  - Viewer Protocol Policy: `redirect-to-https`
  - Minimum Protocol Version: `TLSv1.2_2021`

### Global Resources
- **Route 53 Latency Routing** (`aws_route53_record`)
  - Type: `A`
  - TTL: `60`

## Providers
- **AWS**: All resources are provisioned using the AWS provider.

## Usage

### Prerequisites
- Install [Terraform](https://www.terraform.io/downloads.html).
- Configure AWS credentials using `aws configure` or environment variables.

### Commands
1. **Initialize Terraform**:
   ```bash
   terraform init
   ```
2. **Validate Configuration**:
   ```bash
   terraform validate
   ```
3. **Plan Infrastructure**:
   ```bash
   terraform plan -var-file="terraform.tfvars"
   ```
4. **Apply Changes**:
   ```bash
   terraform apply -var-file="terraform.tfvars"
   ```
5. **Destroy Infrastructure**:
   ```bash
   terraform destroy -var-file="terraform.tfvars"
   ```

### Variables
Define configurable values in `terraform.tfvars`:
```hcl
region = "us-east-1"
primary_instance_class = "db.t3.micro"
secondary_instance_class = "db.t3.micro"
backup_retention_period = 7
ttl = 60
```

### Outputs
- Outputs can be defined in the Terraform configuration to expose resource details such as DNS names, ARNs, or IDs.

## Notes
- Ensure no sensitive values are hardcoded in the configuration files.
- Use `var.*` for all configurable values.
- Follow best practices for securing AWS resources, such as enabling encryption and restricting public access.