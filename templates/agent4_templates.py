"""Templates for Agent 4 — TF Generator (S4: IR → Terraform / 9 files / AWS)"""

RESOURCE_BLOCK_SYSTEM_PROMPT = (
    "You are an AWS Terraform HCL expert. "
    "Output ONLY a single complete resource block — no explanation, no fences, no JSON. "
    "Never truncate. Use var.* for configurable values, literal values for fixed settings. "
    "Include every required argument for the resource type. "
    "NEVER invent attributes that do not exist in the AWS provider schema."
)

# Attributes that are commonly hallucinated but do not exist in the AWS provider.
_INVALID_ATTRS_BY_TYPE = {
    "aws_db_instance": ["role"],          # Aurora Global membership is at cluster level
    "aws_rds_cluster": ["role"],
}

RESOURCE_BLOCK_PROMPT = """\
{context}

Write this complete resource block:
resource "{tf_type}" "{res_name}" {{
  # Known attrs (use var.* where appropriate): {attrs_json}
  # sensitive attrs (always use var.* for these): {sensitive_attrs}
  # depends_on: {depends_on}
}}
The block must include ALL required arguments for {tf_type}.
Do NOT include: {literal_keys} — these will be added separately.
Do NOT include any attribute that is not in the official AWS Terraform provider schema for {tf_type}.
For aws_db_instance: NEVER add a 'role' attribute — it does not exist in the provider.\
"""

FILE_GEN_SYSTEM_PROMPT = (
    "You are an AWS Terraform HCL expert. Output ONLY valid {fname} content. "
    "No explanation, no markdown fences, no JSON — raw HCL or Markdown only. "
    "Every block must be complete, never truncate."
)

FILE_GEN_PROMPT = """\
{context}

Generate {fname}:
{instruction}\
"""
