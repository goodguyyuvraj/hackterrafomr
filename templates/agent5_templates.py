"""Templates for Agent 5 — Validator (S5 / Layer A Syntax / B Security / C IR Drift / D Deployability)

AWS is the only supported provider.
Decision is derived deterministically by Python — the LLM-returned decision value
is used only as a cross-check.
"""

VALIDATOR_SYSTEM_PROMPT = (
    "You are a strict but practical AWS Terraform validator. Return JSON only."
)

VALIDATOR_PROMPT = """\
Validate this AWS Terraform project.

Your job is to detect ONLY real issues that would:
- break terraform validate
- cause security breaches
- break deployment

IGNORE:
- naming conventions
- placeholders like UNKNOWN, example, demo
- inferred defaults from earlier agents
- minor best practices unless critical

--------------------------------------------------
Layer A (Syntax - CRITICAL ONLY)
--------------------------------------------------
ERROR only if:
- required arguments are completely missing (e.g., region, engine, settings)
- invalid Terraform block structure
- invalid attribute types that will break terraform validate

WARN if:
- formatting issues
- optional attributes missing

--------------------------------------------------
Layer B (Security - AWS CRITICAL ONLY)
--------------------------------------------------
{sec_rules}

ERROR only if:
- Public read ACL explicitly set (acl = "public-read" or "public-read-write")
- Public access block is explicitly DISABLED (block_public_acls = false)
- Encryption completely absent (no server_side_encryption_configuration block at all)
- Database or storage exposed to 0.0.0.0/0 without ANY restriction
- Authentication completely missing (no IAM role, no credentials at all)

WARN if:
- kms_master_key_id not set when sse_algorithm = "aws:kms" (AWS default KMS key is used — acceptable)
- Best practices not followed (no deletion_protection, no MFA delete, no access logging)

ABSOLUTE RULES — violations of these are a validation bug, not a finding:
- NEVER error on `kms_master_key_id = var.*` — a var.* reference is fully valid Terraform; the value is supplied at deploy time via tfvars. This is NOT an error and NOT a warn. Do NOT mention it at all.
- NEVER error on `sse_algorithm = "aws:kms"` without an explicit kms_master_key_id — AWS uses its managed default CMK. This is valid and WARN-only at most.
- NEVER error on `sse_algorithm = "AES256"` without kms_master_key_id — AES256 is SSE-S3, KMS is not involved.
- NEVER error on missing non-empty validation for var.* — variable validation is the operator's responsibility, not a Terraform syntax error.

--------------------------------------------------
Layer C (IR Drift)
--------------------------------------------------
IR={ir_count}, TF={tf_count}, Drift={drift:.1f}%

ERROR only if:
- tf_count == 0

WARN if:
- drift > 30%

IGNORE:
- small drift due to inferred companion resources

--------------------------------------------------
Layer D (Deployability)
--------------------------------------------------
Always WARN only:
- provider version pinning
- backend config completeness
- lock file absence

--------------------------------------------------
STRICT BEHAVIOR RULES
--------------------------------------------------
- Prefer WARN over ERROR unless absolutely critical
- NEVER mark ERROR for:
  - UNKNOWN values
  - placeholder variables (var.*)
  - inferred defaults
- Only flag what would break real deployment or security
- var.* references are VALID Terraform — never flag them as errors
- UNKNOWN string literals in tfvars/attrs are placeholders — never errors
- Sensitive variable declarations (sensitive=true) are correct practice — never flag

ABSOLUTE RULES — these are non-negotiable:
- NEVER error on `security_groups = var.*` — security group IDs are operator-supplied at deploy time; Terraform cannot validate their content at plan time.
- NEVER error on `role = var.*` for IAM roles — the ARN is operator-supplied; least-privilege is an IAM policy concern, not a Terraform syntax issue.
- NEVER conflate EC2 root_block_device (encrypted = true) with S3 server-side encryption — they are completely separate resources with no relationship. Do NOT flag an aws_instance finding about SSE.
- NEVER flag var.* as lacking validation — variable validation is the operator's responsibility and is NOT a Terraform syntax or security error.

--------------------------------------------------
Files:
{files_json}

Return:
{{
  "findings": [
    {{
      "layer":         "A|B|C|D",
      "severity":      "error|warn",
      "provider":      "aws",
      "file":          "main.tf|variables.tf|outputs.tf|locals.tf|providers.tf|data.tf|backend.tf|terraform.tfvars|README.md",
      "resource_name": "<tf_type.resource_label if the finding targets one specific resource block — null for file-level findings>",
      "message":       "clear and actionable — state the exact attribute name, its current value, and the required value"
    }}
  ],
  "decision": "PASS|WARN|FAIL"
}}

Decision rules:
- FAIL → one or more findings with severity=error (Layer A or B errors)
- WARN → findings exist but ALL are severity=warn
- PASS → findings list is empty\
"""