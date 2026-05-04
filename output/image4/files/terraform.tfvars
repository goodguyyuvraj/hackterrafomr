aurora_global_primary_engine = "aurora"
aurora_global_primary_instance_class = "db.t3.small"
aurora_global_primary_storage_encrypted = true
aurora_global_primary_backup_retention_period = 7
aurora_global_primary_publicly_accessible = false
aurora_global_primary_deletion_protection = true
aurora_global_primary_skip_final_snapshot = false
aurora_global_primary_auto_minor_version_upgrade = true

dynamodb_global_primary_billing_mode = "PAY_PER_REQUEST"

lambda_primary_runtime = "nodejs18.x"
lambda_primary_memory_size = 128
lambda_primary_timeout = 3

s3_primary_acl = "private"
s3_primary_block_public_acls = true
s3_primary_block_public_policy = true
s3_primary_ignore_public_acls = true
s3_primary_restrict_public_buckets = true
s3_primary_sse_algorithm = "AES256"
s3_primary_force_destroy = false
s3_primary_versioning_enabled = true

cloudfront_primary_viewer_protocol_policy = "redirect-to-https"
cloudfront_primary_minimum_protocol_version = "TLSv1.2_2021"

aurora_global_secondary_engine = "aurora"
aurora_global_secondary_instance_class = "db.t3.small"
aurora_global_secondary_storage_encrypted = true
aurora_global_secondary_backup_retention_period = 7
aurora_global_secondary_publicly_accessible = false
aurora_global_secondary_deletion_protection = true
aurora_global_secondary_skip_final_snapshot = false
aurora_global_secondary_auto_minor_version_upgrade = true

dynamodb_global_secondary_billing_mode = "PAY_PER_REQUEST"

lambda_secondary_runtime = "nodejs18.x"
lambda_secondary_memory_size = 128
lambda_secondary_timeout = 3

s3_secondary_acl = "private"
s3_secondary_block_public_acls = true
s3_secondary_block_public_policy = true
s3_secondary_ignore_public_acls = true
s3_secondary_restrict_public_buckets = true
s3_secondary_sse_algorithm = "AES256"
s3_secondary_force_destroy = false
s3_secondary_versioning_enabled = true

cloudfront_secondary_viewer_protocol_policy = "redirect-to-https"
cloudfront_secondary_minimum_protocol_version = "TLSv1.2_2021"