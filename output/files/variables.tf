variable "aurora_global_primary_engine" {
  type        = string
  description = "The database engine for the Aurora global primary instance."
  default     = "aurora"
}

variable "aurora_global_primary_instance_class" {
  type        = string
  description = "The instance class for the Aurora global primary instance."
  default     = "db.t3.micro"
}

variable "aurora_global_primary_storage_encrypted" {
  type        = bool
  description = "Whether storage encryption is enabled for the Aurora global primary instance."
  default     = true
}

variable "aurora_global_primary_backup_retention_period" {
  type        = number
  description = "The backup retention period for the Aurora global primary instance."
  default     = 7
}

variable "aurora_global_primary_publicly_accessible" {
  type        = bool
  description = "Whether the Aurora global primary instance is publicly accessible."
  default     = false
}

variable "aurora_global_primary_deletion_protection" {
  type        = bool
  description = "Whether deletion protection is enabled for the Aurora global primary instance."
  default     = true
}

variable "aurora_global_primary_skip_final_snapshot" {
  type        = bool
  description = "Whether to skip the final snapshot when deleting the Aurora global primary instance."
  default     = false
}

variable "aurora_global_primary_auto_minor_version_upgrade" {
  type        = bool
  description = "Whether to enable automatic minor version upgrades for the Aurora global primary instance."
  default     = true
}

variable "dynamodb_global_primary_billing_mode" {
  type        = string
  description = "The billing mode for the DynamoDB global primary table."
  default     = "PAY_PER_REQUEST"
}

variable "lambda_primary_runtime" {
  type        = string
  description = "The runtime for the primary Lambda function."
  default     = "nodejs18.x"
}

variable "lambda_primary_memory_size" {
  type        = number
  description = "The memory size for the primary Lambda function."
  default     = 128
}

variable "lambda_primary_timeout" {
  type        = number
  description = "The timeout for the primary Lambda function."
  default     = 3
}

variable "api_gateway_primary_endpoint_configuration" {
  type        = string
  description = "The endpoint configuration for the primary API Gateway."
  default     = "REGIONAL"
}

variable "s3_primary_acl" {
  type        = string
  description = "The ACL for the primary S3 bucket."
  default     = "private"
}

variable "s3_primary_block_public_acls" {
  type        = bool
  description = "Whether to block public ACLs for the primary S3 bucket."
  default     = true
}

variable "s3_primary_block_public_policy" {
  type        = bool
  description = "Whether to block public policies for the primary S3 bucket."
  default     = true
}

variable "s3_primary_ignore_public_acls" {
  type        = bool
  description = "Whether to ignore public ACLs for the primary S3 bucket."
  default     = true
}

variable "s3_primary_restrict_public_buckets" {
  type        = bool
  description = "Whether to restrict public buckets for the primary S3 bucket."
  default     = true
}

variable "s3_primary_sse_algorithm" {
  type        = string
  description = "The server-side encryption algorithm for the primary S3 bucket."
  default     = "AES256"
}

variable "s3_primary_versioning_enabled" {
  type        = bool
  description = "Whether versioning is enabled for the primary S3 bucket."
  default     = true
}

variable "s3_primary_force_destroy" {
  type        = bool
  description = "Whether to force destroy the primary S3 bucket."
  default     = false
}

variable "cloudfront_primary_viewer_protocol_policy" {
  type        = string
  description = "The viewer protocol policy for the primary CloudFront distribution."
  default     = "redirect-to-https"
}

variable "cloudfront_primary_minimum_protocol_version" {
  type        = string
  description = "The minimum protocol version for the primary CloudFront distribution."
  default     = "TLSv1.2_2021"
}

variable "aurora_global_secondary_engine" {
  type        = string
  description = "The database engine for the Aurora global secondary instance."
  default     = "aurora"
}

variable "aurora_global_secondary_instance_class" {
  type        = string
  description = "The instance class for the Aurora global secondary instance."
  default     = "db.t3.micro"
}

variable "aurora_global_secondary_storage_encrypted" {
  type        = bool
  description = "Whether storage encryption is enabled for the Aurora global secondary instance."
  default     = true
}

variable "aurora_global_secondary_backup_retention_period" {
  type        = number
  description = "The backup retention period for the Aurora global secondary instance."
  default     = 7
}

variable "aurora_global_secondary_publicly_accessible" {
  type        = bool
  description = "Whether the Aurora global secondary instance is publicly accessible."
  default     = false
}

variable "aurora_global_secondary_deletion_protection" {
  type        = bool
  description = "Whether deletion protection is enabled for the Aurora global secondary instance."
  default     = true
}

variable "aurora_global_secondary_skip_final_snapshot" {
  type        = bool
  description = "Whether to skip the final snapshot when deleting the Aurora global secondary instance."
  default     = false
}

variable "aurora_global_secondary_auto_minor_version_upgrade" {
  type        = bool
  description = "Whether to enable automatic minor version upgrades for the Aurora global secondary instance."
  default     = true
}

variable "dynamodb_global_secondary_billing_mode" {
  type        = string
  description = "The billing mode for the DynamoDB global secondary table."
  default     = "PAY_PER_REQUEST"
}

variable "lambda_secondary_runtime" {
  type        = string
  description = "The runtime for the secondary Lambda function."
  default     = "nodejs18.x"
}

variable "lambda_secondary_memory_size" {
  type        = number
  description = "The memory size for the secondary Lambda function."
  default     = 128
}

variable "lambda_secondary_timeout" {
  type        = number
  description = "The timeout for the secondary Lambda function."
  default     = 3
}

variable "api_gateway_secondary_endpoint_configuration" {
  type        = string
  description = "The endpoint configuration for the secondary API Gateway."
  default     = "REGIONAL"
}

variable "s3_secondary_acl" {
  type        = string
  description = "The ACL for the secondary S3 bucket."
  default     = "private"
}

variable "s3_secondary_block_public_acls" {
  type        = bool
  description = "Whether to block public ACLs for the secondary S3 bucket."
  default     = true
}

variable "s3_secondary_block_public_policy" {
  type        = bool
  description = "Whether to block public policies for the secondary S3 bucket."
  default     = true
}

variable "s3_secondary_ignore_public_acls" {
  type        = bool
  description = "Whether to ignore public ACLs for the secondary S3 bucket."
  default     = true
}

variable "s3_secondary_restrict_public_buckets" {
  type        = bool
  description = "Whether to restrict public buckets for the secondary S3 bucket."
  default     = true
}

variable "s3_secondary_sse_algorithm" {
  type        = string
  description = "The server-side encryption algorithm for the secondary S3 bucket."
  default     = "AES256"
}

variable "s3_secondary_versioning_enabled" {
  type        = bool
  description = "Whether versioning is enabled for the secondary S3 bucket."
  default     = true
}

variable "s3_secondary_force_destroy" {
  type        = bool
  description = "Whether to force destroy the secondary S3 bucket."
  default     = false
}

variable "cloudfront_secondary_viewer_protocol_policy" {
  type        = string
  description = "The viewer protocol policy for the secondary CloudFront distribution."
  default     = "redirect-to-https"
}

variable "cloudfront_secondary_minimum_protocol_version" {
  type        = string
  description = "The minimum protocol version for the secondary CloudFront distribution."
  default     = "TLSv1.2_2021"
}

variable "route_53_latency_routing_type" {
  type        = string
  description = "The record type for Route 53 latency routing."
  default     = "A"
}

variable "route_53_latency_routing_ttl" {
  type        = number
  description = "The TTL for Route 53 latency routing."
  default     = 60
}