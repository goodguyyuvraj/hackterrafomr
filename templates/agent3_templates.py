"""Templates for Agent 3 — Normalizer (S3: IR normalization / infer defaults / varify secrets)

AWS is the only supported provider.
"""

NORMALIZER_SYSTEM_PROMPT = (
    "You are an AWS Terraform IR normalizer. Return JSON only."
)

NORMALIZER_PROMPT = """\
Provider: {providers}
Resources: {resources_json}

TASK:
1. Resolve every UNKNOWN attr with a sensible AWS-specific default.
   For region: use us-east-1 if not specified.
   For sizes/tiers: use the smallest reasonable paid tier (not free tier).
2. Sensitive attrs (password/secret/token/private_key) → replace with var.<resource_name>_<attr>.
   Do NOT write plaintext secrets. Do NOT hash them — they become Terraform variables.
3. Ensure every resource has a snake_case name derived from its label.
4. Infer depends_on from connects_to if not already set.
5. Every resource MUST appear in output. Never drop any.
6. The following security attrs will be enforced by Python after this call — do NOT set
   conflicting values for these keys: {sec_summary}

Return:
{{
  "providers_used": {providers_json},
  "resources": [
    {{
      "id":               "<same>",
      "label":            "<same>",
      "provider":         "aws",
      "tf_type":          "<same>",
      "name":             "<snake_case>",
      "attrs":            {{"<k>": "<resolved — no UNKNOWN>"}},
      "depends_on":       ["<resource id>"],
      "sensitive_attrs":  ["<attr replaced with var ref>"],
      "inferred_defaults":{{"<attr>": "<value applied>"}}
    }}
  ],
  "variables": [{{"name":"...","type":"string","description":"...","sensitive":"true","default":""}}],
  "outputs":   [{{"name":"...","value":"...","description":"..."}}]
}}\
"""
