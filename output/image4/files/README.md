# AWS Infrastructure

This repository contains Terraform configurations for deploying an AWS infrastructure. The setup includes resources for a global primary and secondary architecture, leveraging services such as Aurora, DynamoDB, Lambda, API Gateway, S3, CloudFront, and Route 53.

## Resources

### Primary Region Resources
- **Aurora Global Primary** (`aws_db_instance`)
  - Engine: `aurora`
  - Instance Class: `db.t3.small`
  - Storage Encrypted: `true`
  - Backup Retention Period: `7`
  - Publicly Accessible: `false`
  - Deletion Protection: `true`
  - Auto Minor Version Upgrade: `true`

- **DynamoDB Global Primary** (`aws_dynamodb_table`)
  - Billing Mode: `PAY_PER_REQUEST`

- **Lambda Primary** (`aws_lambda_function`)
  - Runtime: `nodejs18.x`
  - Memory Size: `128`
  - Timeout: `3`

- **API Gateway Primary** (`aws_api_gateway_rest_api`)

- **S3 Primary** (`aws_s3_bucket`)
  - ACL: `private`
  - Block Public ACLs: `true`
  - Block Public Policy: `true`
  - Ignore Public ACLs: `true`
  - Restrict Public Buckets: `true`
  - SSE Algorithm: `AES256`
  - Force Destroy: `false`
  - Versioning Enabled: `true`

- **CloudFront Primary** (`aws_cloudfront_distribution`)
  - Viewer Protocol Policy: `redirect-to-https`
  - Minimum Protocol Version: `TLSv1.2_2021`

### Secondary Region Resources
- **Aurora Global Secondary** (`aws_db_instance`)
  - Engine: `aurora`
  - Instance Class: `db.t3.small`
  - Storage Encrypted: `true`
  - Backup Retention Period: `7`
  - Publicly Accessible: `false`
  - Deletion Protection: `true`
  - Auto Minor Version Upgrade: `true`

- **DynamoDB Global Secondary** (`aws_dynamodb_table`)
  - Billing Mode: `PAY_PER_REQUEST`

- **Lambda Secondary** (`aws_lambda_function`)
  - Runtime: `nodejs18.x`
  - Memory Size: `128`
  - Timeout: `3`

- **API Gateway Secondary** (`aws_api_gateway_rest_api`)

- **S3 Secondary** (`aws_s3_bucket`)
  - ACL: `private`
  - Block Public ACLs: `true`
  - Block Public Policy: `true`
  - Ignore Public ACLs: `true`
  - Restrict Public Buckets: `true`
  - SSE Algorithm: `AES256`
  - Force Destroy: `false`
  - Versioning Enabled: `true`

- **CloudFront Secondary** (`aws_cloudfront_distribution`)
  - Viewer Protocol Policy: `redirect-to-https`
  - Minimum Protocol Version: `TLSv1.2_2021`

### Global Resources
- **Route 53 Latency Routing** (`aws_route53_record`)

## Providers
- **AWS**: All resources are provisioned using the AWS provider.

## Usage

### Prerequisites
- Install Terraform: [Terraform Installation Guide](https://developer.hashicorp.com/terraform/downloads)
- Configure AWS credentials:
  ```bash
  export AWS_ACCESS_KEY_ID=<your-access-key-id>
  export AWS_SECRET_ACCESS_KEY=<your-secret-access-key>
  export AWS_DEFAULT_REGION=<your-default-region>
  ```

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

## Variables
All configurable values are defined in `variables.tf`. Sensitive values should be provided via `terraform.tfvars` or environment variables.

### Example `terraform.tfvars`
```hcl
region = "us-east-1"
```

## Notes
- Ensure no hardcoded secrets are present in the configuration files.
- Use `var.*` for all configurable values.
- Follow best practices for securing sensitive data.