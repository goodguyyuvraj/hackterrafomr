resource "aws_db_instance" "aurora_global_primary" {
  identifier              = var.aurora_global_primary_identifier
  engine                  = "aurora"
  instance_class          = "db.t3.micro"
  allocated_storage       = var.aurora_global_primary_allocated_storage
  db_subnet_group_name    = var.aurora_global_primary_db_subnet_group_name
  vpc_security_group_ids  = var.aurora_global_primary_vpc_security_group_ids
  backup_retention_period = 7
  depends_on              = [aws_lambda_function.lambda_primary]
  # security-required (hardcoded, not variable-ized)
  storage_encrypted = true
  publicly_accessible = false
  deletion_protection = true
  skip_final_snapshot = false
  auto_minor_version_upgrade = true
}

resource "aws_dynamodb_table" "dynamodb_global_primary" {
  name           = var.dynamodb_global_primary_name
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = var.dynamodb_global_primary_hash_key

  attribute {
    name = var.dynamodb_global_primary_hash_key
    type = var.dynamodb_global_primary_hash_key_type
  }

  tags = var.dynamodb_global_primary_tags
}

resource "aws_lambda_function" "lambda_primary" {
  function_name    = var.lambda_primary_function_name
  runtime          = "nodejs18.x"
  role             = var.lambda_primary_role_arn
  handler          = var.lambda_primary_handler
  memory_size      = 128
  timeout          = 3
  source_code_hash = var.lambda_primary_source_code_hash
  filename         = var.lambda_primary_filename
}

resource "aws_api_gateway_rest_api" "api_gateway_primary" {
  name                     = var.api_gateway_primary_name
  endpoint_configuration   = {
    types = ["REGIONAL"]
  }
}

resource "aws_s3_bucket" "s3_primary" {
  bucket = var.s3_primary_bucket_name

  server_side_encryption_configuration {
    rule {
      apply_server_side_encryption_by_default {
        sse_algorithm = "AES256"
      }
    }
  }

  versioning {
    enabled = true
  }

  public_access_block_configuration {
    block_public_acls       = true
    block_public_policy     = true
    ignore_public_acls      = true
    restrict_public_buckets = true
  }

  depends_on = [aws_api_gateway_rest_api.api_gateway_primary]
  # security-required (hardcoded, not variable-ized)
  acl = "private"
  force_destroy = false
}

resource "aws_cloudfront_distribution" "cloudfront_primary" {
  origin {
    domain_name = var.origin_domain_name
    origin_id   = var.origin_id

    custom_origin_config {
      origin_protocol_policy = var.origin_protocol_policy
    }
  }

  enabled             = var.enabled
  is_ipv6_enabled     = var.is_ipv6_enabled
  default_root_object = var.default_root_object

  default_cache_behavior {
    target_origin_id       = var.target_origin_id
    viewer_protocol_policy = "redirect-to-https"

    forwarded_values {
      query_string = var.query_string

      cookies {
        forward = var.cookies_forward
      }
    }

    allowed_methods  = var.allowed_methods
    cached_methods   = var.cached_methods
    compress         = var.compress
    min_ttl          = var.min_ttl
    default_ttl      = var.default_ttl
    max_ttl          = var.max_ttl
  }

  restrictions {
    geo_restriction {
      restriction_type = var.restriction_type
      locations        = var.locations
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = var.cloudfront_default_certificate
    minimum_protocol_version       = "TLSv1.2_2021"
  }

  tags = var.tags
}

resource "aws_db_instance" "aurora_global_secondary" {
  identifier              = var.aurora_global_secondary_identifier
  engine                  = "aurora"
  instance_class          = "db.t3.micro"
  allocated_storage       = var.allocated_storage
  backup_retention_period = 7
  db_subnet_group_name    = var.db_subnet_group_name
  vpc_security_group_ids  = var.vpc_security_group_ids
  username                = var.username
  password                = var.password
  parameter_group_name    = var.parameter_group_name
  depends_on              = [aws_lambda_function.lambda_secondary]
  # security-required (hardcoded, not variable-ized)
  storage_encrypted = true
  publicly_accessible = false
  deletion_protection = true
  skip_final_snapshot = false
  auto_minor_version_upgrade = true
}

resource "aws_dynamodb_table" "dynamodb_global_secondary" {
  name           = var.dynamodb_table_name
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = var.hash_key

  attribute {
    name = var.hash_key
    type = var.hash_key_type
  }

  tags = var.tags
}

resource "aws_lambda_function" "lambda_secondary" {
  function_name       = var.lambda_secondary_function_name
  runtime             = "nodejs18.x"
  role                = var.lambda_secondary_role_arn
  handler             = var.lambda_secondary_handler
  memory_size         = 128
  timeout             = 3
  source_code_hash    = var.lambda_secondary_source_code_hash
  filename            = var.lambda_secondary_filename
}

resource "aws_api_gateway_rest_api" "api_gateway_secondary" {
  name                     = var.api_gateway_secondary_name
  endpoint_configuration   = {
    types = ["REGIONAL"]
  }
}

resource "aws_s3_bucket" "s3_secondary" {
  bucket = var.s3_secondary_bucket_name

  server_side_encryption_configuration {
    rule {
      apply_server_side_encryption_by_default {
        sse_algorithm = "AES256"
      }
    }
  }

  versioning {
    enabled = true
  }

  public_access_block_configuration {
    block_public_acls       = true
    block_public_policy     = true
    ignore_public_acls      = true
    restrict_public_buckets = true
  }

  depends_on = [aws_api_gateway_rest_api.api_gateway_secondary]
  # security-required (hardcoded, not variable-ized)
  acl = "private"
  force_destroy = false
}

resource "aws_cloudfront_distribution" "cloudfront_secondary" {
  origin {
    domain_name = var.origin_domain_name
    origin_id   = var.origin_id

    custom_origin_config {
      origin_protocol_policy = var.origin_protocol_policy
    }
  }

  enabled             = var.enabled
  is_ipv6_enabled     = var.is_ipv6_enabled
  default_cache_behavior {
    target_origin_id       = var.target_origin_id
    viewer_protocol_policy = "redirect-to-https"

    forwarded_values {
      query_string = var.query_string

      cookies {
        forward = var.cookies_forward
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = var.restriction_type
      locations        = var.geo_restriction_locations
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = var.cloudfront_default_certificate
    minimum_protocol_version       = "TLSv1.2_2021"
  }
}

resource "aws_route53_record" "route_53_latency_routing" {
  name    = var.route53_record_name
  zone_id = var.route53_zone_id
  type    = "A"
  ttl     = 60
  records = var.route53_record_values

  depends_on = [
    aws_cloudfront_distribution.cloudfront_primary,
    aws_cloudfront_distribution.cloudfront_secondary
  ]
}