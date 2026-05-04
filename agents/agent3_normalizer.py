"""Agent 3 — Normalizer (S3)

Converts the enriched resource list into a fully normalized Intermediate
Representation (IR).  Enforces AWS security baselines, varifies secrets,
and infers safe defaults.

Single-pass — no retry loops.  Execution I/O written to
output/trace/agent3_normalizer/ for observability.
"""
import json
import re
from state import State, ask_json
from agent_trace import record
from templates.agent3_templates import NORMALIZER_SYSTEM_PROMPT, NORMALIZER_PROMPT

# ── AWS security attribute baselines ─────────────────────────────────────────
# Applied to every matching resource type. Values here are DEFAULTS:
# they fill missing/UNKNOWN attrs only — they never overwrite user-provided values.
SECURITY_ATTRS: dict[str, dict] = {
    "aws_s3_bucket": {
        "acl":                     "private",
        "force_destroy":           "false",
        "versioning_enabled":      "true",
        "sse_algorithm":           "AES256",
        "block_public_acls":       "true",
        "block_public_policy":     "true",
        "ignore_public_acls":      "true",
        "restrict_public_buckets": "true",
    },
    "aws_s3_bucket_public_access_block": {
        "block_public_acls":       "true",
        "block_public_policy":     "true",
        "ignore_public_acls":      "true",
        "restrict_public_buckets": "true",
    },
    "aws_s3_bucket_versioning": {"versioning_enabled": "true"},
    "aws_s3_bucket_server_side_encryption_configuration": {"sse_algorithm": "AES256"},
    "aws_instance": {
        "monitoring":                  "true",
        "ebs_optimized":               "true",
        "root_block_device_encrypted": "true",
        "associate_public_ip_address": "false",
        "metadata_http_tokens":        "required",   # IMDSv2
        "metadata_http_endpoint":      "enabled",
    },
    "aws_launch_template": {
        "ebs_optimized":          "true",
        "metadata_http_tokens":   "required",
        "metadata_http_endpoint": "enabled",
    },
    "aws_db_instance": {
        "storage_encrypted":          "true",
        "backup_retention_period":    "7",
        "publicly_accessible":        "false",
        "deletion_protection":        "true",
        "skip_final_snapshot":        "false",
        "auto_minor_version_upgrade": "true",
    },
    "aws_rds_cluster": {
        "storage_encrypted":       "true",
        "backup_retention_period": "7",
        "deletion_protection":     "true",
        "skip_final_snapshot":     "false",
    },
    "aws_kms_key":         {"enable_key_rotation": "true"},
    "aws_ebs_volume":      {"encrypted": "true"},
    "aws_efs_file_system": {"encrypted": "true"},
    "aws_lb": {
        "enable_deletion_protection": "true",
        "drop_invalid_header_fields": "true",
    },
    "aws_cloudfront_distribution": {
        "viewer_protocol_policy":   "redirect-to-https",
        "minimum_protocol_version": "TLSv1.2_2021",
    },
    "aws_vpc": {
        "enable_dns_support":    "true",
        "enable_dns_hostnames":  "true",
    },
    "aws_flow_log":   {"traffic_type": "ALL"},
    "aws_cloudtrail": {
        "is_multi_region_trail":         "true",
        "enable_log_file_validation":    "true",
        "include_global_service_events": "true",
    },
    "aws_sqs_queue": {"sse_enabled": "true"},
    "aws_elasticache_replication_group": {
        "at_rest_encryption_enabled": "true",
        "transit_encryption_enabled": "true",
        "automatic_failover_enabled": "true",
    },
    "aws_opensearch_domain": {
        "encrypt_at_rest":        "true",
        "node_to_node_encryption": "true",
        "enforce_https":           "true",
    },
    "aws_iam_role": {"max_session_duration": "3600"},
}

# ── AWS security guardrail signals ───────────────────────────────────────────
# Written to resource.validation_flags — not into attrs.
# Used by agent5 to produce actionable findings.
SECURITY_FLAGS: dict[str, dict] = {
    "aws_iam_policy": {
        "deny_wildcard_action":             "true",
        "deny_wildcard_resource_for_write": "true",
        "description_required":             "true",
    },
    "aws_iam_role_policy":  {"inline_policies_disallowed": "true"},
    "aws_iam_user":         {"users_disallowed_prefer_sso": "true"},
    "aws_iam_access_key":   {"access_keys_disallowed": "true", "if_allowed_must_rotate_days": "90"},
    "aws_cloudtrail":       {"kms_key_id_required": "true"},
    "aws_kms_key":          {"rotation_period_required": "true"},
    "aws_sns_topic":        {"kms_master_key_id_required": "true"},
    "aws_sqs_queue":        {"kms_master_key_id_required": "true"},
}

# ── Secret varification ───────────────────────────────────────────────────────
# Sensitive attr patterns — converted to var.* references, never plaintext.
_SECRET_RE = re.compile(r"(password|secret|token|private_key|client_secret)", re.I)


def _varify_secrets(attrs: dict, resource_name: str) -> tuple[dict, list[str], dict]:
    """Replace sensitive plaintext values with var.* references.
    Returns (clean_attrs, sensitive_attr_names, variables_to_declare).
    """
    clean, sensitive, variables = {}, [], {}
    for k, v in attrs.items():
        if _SECRET_RE.search(k) and str(v) not in ("", "UNKNOWN") and not str(v).startswith("var."):
            var_name = f"{resource_name}_{k}"
            clean[k] = f"var.{var_name}"
            sensitive.append(k)
            variables[var_name] = {
                "name":        var_name,
                "type":        "string",
                "description": f"Sensitive value for {resource_name}.{k}",
                "sensitive":   "true",
                "default":     "",
            }
        else:
            clean[k] = v
    return clean, sensitive, variables


def _snake(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def _derive_name_source(r: dict, llm_had_name: bool) -> str:
    """Determine the name_source tag for an IR resource.

    IMAGE   – name closely matches the diagram label extracted by Agent 1
    AUTO    – LLM provided a name in its output that doesn't match the label
    DEFAULT – name was missing from LLM output and was synthesised by _snake()
    """
    name  = (r.get("name") or "").lower().strip()
    label = (r.get("label") or r.get("id") or "").lower().strip()
    label_snake = re.sub(r"[^a-z0-9]+", "_", label).strip("_")

    if not llm_had_name:
        # _snake() fallback was used — system-generated default
        return "DEFAULT"
    if label_snake and (name == label_snake or name.startswith(label_snake)):
        # Name is a direct derivative of the diagram label → IMAGE
        return "IMAGE"
    # LLM invented a name not rooted in the diagram label
    return "AUTO"


# ── Agent ─────────────────────────────────────────────────────────────────────

async def agent3_normalizer(state: State) -> dict:
    resources_in = state.get("resources", [])

    # Summary of security attrs for this run's resource types (informs the LLM)
    sec_summary = "; ".join(
        f"{tf}: {', '.join(a)}"
        for tf, a in SECURITY_ATTRS.items()
        if any(r.get("tf_type") == tf for r in resources_in)
    )

    result = await ask_json(
        NORMALIZER_SYSTEM_PROMPT,
        NORMALIZER_PROMPT.format(
            providers="aws",
            resources_json=json.dumps(resources_in, indent=2),
            sec_summary=sec_summary,
            providers_json='["aws"]',
        ),
    )

    all_variables: dict = {}

    for r in result.get("resources", []):
        tf_type = r.get("tf_type", "")

        # 1. Ensure name + tag its source
        llm_had_name = bool(r.get("name"))
        if not llm_had_name:
            r["name"] = _snake(r.get("label", r.get("id", "resource")))
        r.setdefault("name_source", _derive_name_source(r, llm_had_name))

        r.setdefault("attrs", {})
        r.setdefault("sensitive_attrs", [])
        r.setdefault("inferred_defaults", {})
        r.setdefault("depends_on", [])

        # 2. Varify secrets — Python owns this, not the LLM
        clean, sensitive, variables = _varify_secrets(r["attrs"], r["name"])
        r["attrs"] = clean
        r["sensitive_attrs"] = list(set(r["sensitive_attrs"] + sensitive))
        all_variables.update(variables)

        # 3. Enforce SECURITY_ATTRS — fill missing/UNKNOWN only (never overwrite)
        for attr, val in SECURITY_ATTRS.get(tf_type, {}).items():
            if str(r["attrs"].get(attr, "UNKNOWN")).upper() in ("UNKNOWN", ""):
                r["attrs"][attr] = val
                r["inferred_defaults"][attr] = val

        # 4. Attach SECURITY_FLAGS as validation signals (separate from attrs)
        if tf_type in SECURITY_FLAGS:
            r["validation_flags"] = SECURITY_FLAGS[tf_type]

    # Merge LLM-declared variables with Python-generated ones (Python wins on conflicts)
    llm_vars = {v["name"]: v for v in result.get("variables", [])}
    llm_vars.update(all_variables)
    result["variables"] = list(llm_vars.values())

    output = {"ir": result}
    record(
        "agent3_normalizer",
        {"resource_count": len(resources_in)},
        {"ir_resource_count": len(result.get("resources", []))},
        "",
    )
    return output