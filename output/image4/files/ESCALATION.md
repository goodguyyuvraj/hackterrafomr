# Human Escalation Report
Providers: AWS | Retries: 0 | Nodes: 13

## Validation failures
- [Layer B] [AWS] The 'acl' attribute is set to 'private', which is valid, but the 'server_side_encryption_configuration' block is missing a 'kms_master_key_id' when 'sse_algorithm' is 'aws:kms'. This is a security concern if a custom KMS key is required. (main.tf)
- [Layer B] [AWS] The 'acl' attribute is set to 'private', which is valid, but the 'server_side_encryption_configuration' block is missing a 'kms_master_key_id' when 'sse_algorithm' is 'aws:kms'. This is a security concern if a custom KMS key is required. (main.tf)

## Recommended actions
1. Review and fix the HCL files in this folder.
2. Run terraform validate and terraform fmt locally.
3. Fix all Layer B security findings before deploying.
Validation failed — single-pass pipeline, no automatic retries.