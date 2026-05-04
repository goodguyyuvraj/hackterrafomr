output "aurora_global_primary_id" {
  value = aws_db_instance.aurora_global_primary.id
}

output "aurora_global_primary_name" {
  value = aws_db_instance.aurora_global_primary.name
}

output "aurora_global_primary_endpoint" {
  value = aws_db_instance.aurora_global_primary.endpoint
}

output "aurora_global_primary_arn" {
  value = aws_db_instance.aurora_global_primary.arn
}

output "dynamodb_global_primary_id" {
  value = aws_dynamodb_table.dynamodb_global_primary.id
}

output "dynamodb_global_primary_name" {
  value = aws_dynamodb_table.dynamodb_global_primary.name
}

output "dynamodb_global_primary_arn" {
  value = aws_dynamodb_table.dynamodb_global_primary.arn
}

output "lambda_primary_id" {
  value = aws_lambda_function.lambda_primary.id
}

output "lambda_primary_name" {
  value = aws_lambda_function.lambda_primary.name
}

output "lambda_primary_arn" {
  value = aws_lambda_function.lambda_primary.arn
}

output "api_gateway_primary_id" {
  value = aws_api_gateway_rest_api.api_gateway_primary.id
}

output "api_gateway_primary_name" {
  value = aws_api_gateway_rest_api.api_gateway_primary.name
}

output "api_gateway_primary_arn" {
  value = aws_api_gateway_rest_api.api_gateway_primary.arn
}

output "s3_primary_id" {
  value = aws_s3_bucket.s3_primary.id
}

output "s3_primary_name" {
  value = aws_s3_bucket.s3_primary.bucket
}

output "s3_primary_arn" {
  value = aws_s3_bucket.s3_primary.arn
}

output "cloudfront_primary_id" {
  value = aws_cloudfront_distribution.cloudfront_primary.id
}

output "cloudfront_primary_name" {
  value = aws_cloudfront_distribution.cloudfront_primary.domain_name
}

output "cloudfront_primary_arn" {
  value = aws_cloudfront_distribution.cloudfront_primary.arn
}

output "aurora_global_secondary_id" {
  value = aws_db_instance.aurora_global_secondary.id
}

output "aurora_global_secondary_name" {
  value = aws_db_instance.aurora_global_secondary.name
}

output "aurora_global_secondary_endpoint" {
  value = aws_db_instance.aurora_global_secondary.endpoint
}

output "aurora_global_secondary_arn" {
  value = aws_db_instance.aurora_global_secondary.arn
}

output "dynamodb_global_secondary_id" {
  value = aws_dynamodb_table.dynamodb_global_secondary.id
}

output "dynamodb_global_secondary_name" {
  value = aws_dynamodb_table.dynamodb_global_secondary.name
}

output "dynamodb_global_secondary_arn" {
  value = aws_dynamodb_table.dynamodb_global_secondary.arn
}

output "lambda_secondary_id" {
  value = aws_lambda_function.lambda_secondary.id
}

output "lambda_secondary_name" {
  value = aws_lambda_function.lambda_secondary.name
}

output "lambda_secondary_arn" {
  value = aws_lambda_function.lambda_secondary.arn
}

output "api_gateway_secondary_id" {
  value = aws_api_gateway_rest_api.api_gateway_secondary.id
}

output "api_gateway_secondary_name" {
  value = aws_api_gateway_rest_api.api_gateway_secondary.name
}

output "api_gateway_secondary_arn" {
  value = aws_api_gateway_rest_api.api_gateway_secondary.arn
}

output "s3_secondary_id" {
  value = aws_s3_bucket.s3_secondary.id
}

output "s3_secondary_name" {
  value = aws_s3_bucket.s3_secondary.bucket
}

output "s3_secondary_arn" {
  value = aws_s3_bucket.s3_secondary.arn
}

output "cloudfront_secondary_id" {
  value = aws_cloudfront_distribution.cloudfront_secondary.id
}

output "cloudfront_secondary_name" {
  value = aws_cloudfront_distribution.cloudfront_secondary.domain_name
}

output "cloudfront_secondary_arn" {
  value = aws_cloudfront_distribution.cloudfront_secondary.arn
}

output "route_53_latency_routing_id" {
  value = aws_route53_record.route_53_latency_routing.id
}

output "route_53_latency_routing_name" {
  value = aws_route53_record.route_53_latency_routing.name
}

output "route_53_latency_routing_arn" {
  value = aws_route53_record.route_53_latency_routing.arn
}