terraform {
  backend "s3" {
    bucket         = var.backend_bucket_name
    key            = var.backend_key
    region         = var.backend_region
    encrypt        = true
    dynamodb_table = var.backend_dynamodb_table
  }
  # [Agent6-Fix] Added missing required arguments for backend configuration
}