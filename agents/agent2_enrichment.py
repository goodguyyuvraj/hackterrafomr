"""Agent 2 — Enrichment (S2) and Q&A Merge (S2b)

Maps extracted nodes to canonical AWS Terraform resource types,
identifies missing attributes, and generates clarification questions.
Questions are asked ONCE per pipeline run.  If the user provides no
answer the YAML defaults are applied — no re-asking, no looping.

Per-execution I/O is written to output/trace/agent2_*/ for observability.
"""
import json
from state import State, ask_json
from guardrails import check_enrichment, check_unknown_ratio
from resource_loader import get_questions, apply_defaults
from templates.agent2_templates import (
    ENRICHMENT_SYSTEM_PROMPT, ENRICHMENT_PROMPT,
    QA_MERGE_SYSTEM_PROMPT, QA_MERGE_PROMPT,
    QUESTION_GEN_SYSTEM_PROMPT, QUESTION_GEN_PROMPT,
)
from agent_trace import record as _record

# ── Security overrides (always enforced, never relaxable) ─────────────────────
# These values are injected into every S3 bucket regardless of user input.
SECURITY_OVERRIDES: dict[str, dict] = {
    "aws_s3_bucket": {
        "acl":                     "private",
        "block_public_acls":       "true",
        "block_public_policy":     "true",
        "ignore_public_acls":      "true",
        "restrict_public_buckets": "true",
        # Use AES256 (SSE-S3) not aws:kms — AES256 requires no KMS key ARN
        # and is always valid without additional configuration.
        "sse_algorithm":           "AES256",
    },
}

# ── Required attrs per AWS tf_type ────────────────────────────────────────────
# "name" and "region" are handled globally and excluded here.
REQUIRED_ATTRS: dict[str, list[str]] = {
    "aws_instance": [
        "instance_type", "ami",
        "subnet_id", "associate_public_ip_address", "vpc_security_group_ids",
        "iam_instance_profile",
    ],
    "aws_db_instance": [
        "engine", "engine_version", "instance_class", "allocated_storage", "storage_type",
        "publicly_accessible", "vpc_security_group_ids", "db_subnet_group_name",
        "username", "password", "iam_database_authentication_enabled",
    ],
    "aws_s3_bucket": ["versioning_enabled", "cors_rule", "bucket_policy"],
    "aws_eks_cluster": [
        "version", "endpoint_private_access", "endpoint_public_access",
        "subnet_ids", "role_arn",
    ],
    "aws_lambda_function": [
        "runtime", "memory_size", "timeout", "filename", "handler",
        "vpc_subnet_ids", "vpc_security_group_ids", "role",
    ],
    "aws_lb":             ["load_balancer_type", "internal", "subnets", "security_groups"],
    "aws_vpc":            ["cidr_block", "enable_dns_hostnames"],
    "aws_security_group": [
        "ingress_from_port", "ingress_to_port", "ingress_protocol",
        "ingress_cidr_blocks", "egress_cidr_blocks",
    ],
    "aws_cloudfront_distribution": ["origins", "default_cache_behavior", "viewer_certificate"],
    "aws_iam_role": ["assume_role_policy", "managed_policy_arns"],
}

# type_hint → tf_type (AWS only)
TYPE_HINT_MAP: dict[str, str] = {
    "EC2":           "aws_instance",
    "RDS":           "aws_db_instance",
    "S3":            "aws_s3_bucket",
    "ALB":           "aws_lb",
    "ELB":           "aws_lb",
    "Lambda":        "aws_lambda_function",
    "EKS":           "aws_eks_cluster",
    "VPC":           "aws_vpc",
    "SecurityGroup": "aws_security_group",
    "CloudFront":    "aws_cloudfront_distribution",
    "IAMRole":       "aws_iam_role",
}
_TYPE_TABLE = "\n".join(f"  {h:16s} → {t}" for h, t in TYPE_HINT_MAP.items())

# Pillar sets for question taxonomy
_ACCESS = {
    "subnet_id", "subnet_ids", "vpc_subnet_ids", "subnets",
    "associate_public_ip_address", "publicly_accessible",
    "vpc_security_group_ids", "security_groups", "db_subnet_group_name",
    "endpoint_private_access", "endpoint_public_access", "internal",
    "ingress_from_port", "ingress_to_port", "ingress_protocol",
    "ingress_cidr_blocks", "egress_cidr_blocks", "cors_rule",
}
_PERMS = {
    "iam_instance_profile", "role", "role_arn",
    "iam_database_authentication_enabled", "username", "password",
    "bucket_policy", "assume_role_policy", "managed_policy_arns",
}

def _pillar(a: str) -> str:
    return "PERMISSIONS" if a in _PERMS else "ACCESS" if a in _ACCESS else "TYPE"

# ── Helpers ───────────────────────────────────────────────────────────────────

def _apply_security_overrides(resources: list) -> None:
    for r in resources:
        r.setdefault("attrs", {})
        r["attrs"].update(SECURITY_OVERRIDES.get(r.get("tf_type", ""), {}))


# Attrs that come from diagram labels but are NOT valid Terraform attributes.
# These are descriptive annotations added by architects to label their diagrams.
# They must be removed before code generation to prevent terraform validate errors.
_DIAGRAM_ONLY_ATTRS: set[str] = {
    "role",           # e.g. "primary"/"secondary" on RDS/Aurora nodes
    "replication",    # e.g. "global" on DynamoDB/Aurora
    "distribution",   # e.g. "global" on CloudFront nodes
    "storage",        # e.g. "object" on S3 nodes
    "protocol",       # e.g. "HTTPS" on API Gateway (use specific attrs instead)
    "routing-policy", # e.g. "latency" on Route53 nodes
    "routing_policy", # snake_case variant
}


def _strip_diagram_annotations(resources: list) -> None:
    """Remove attrs that are diagram-only labels — not valid Terraform attributes.

    Agent 1 faithfully extracts every text annotation it sees on the diagram,
    including architectural labels like 'role: primary', 'replication: global'.
    These are meaningful for humans reading the diagram but are NOT valid HCL
    arguments and will cause `terraform validate` to fail.

    This function removes them from attrs before code generation.
    The information is preserved in the resource label and connects_to
    (e.g. 'aurora-global-primary' already encodes the role).
    """
    for r in resources:
        attrs = r.get("attrs", {})
        for key in list(attrs):
            # Remove exact matches
            if key in _DIAGRAM_ONLY_ATTRS:
                del attrs[key]
                continue
            # Remove attrs whose VALUE is a pure architectural annotation
            val = str(attrs[key]).lower()
            if val in ("primary", "secondary", "global", "object", "latency"):
                del attrs[key]


def _normalize_resources(resources: list) -> None:
    for i, r in enumerate(resources):
        r.setdefault("label", r.get("id", f"resource_{i}"))
        r.setdefault("provider", "aws")
        r.setdefault("attrs", {})
        r.setdefault("connects_to", [])
        r.setdefault("type_hint", "")



def _missing(resources: list) -> dict[str, list[str]]:
    return {
        r.get("label", "?"): [
            a for a in REQUIRED_ATTRS.get(r.get("tf_type", ""), [])
            if str(r.get("attrs", {}).get(a, "UNKNOWN")).upper() == "UNKNOWN"
        ]
        for r in resources
        if any(
            str(r.get("attrs", {}).get(a, "UNKNOWN")).upper() == "UNKNOWN"
            for a in REQUIRED_ATTRS.get(r.get("tf_type", ""), [])
        )
    }


def _strip_unknown(resources: list) -> None:
    for r in resources:
        r["attrs"] = {k: v for k, v in r.get("attrs", {}).items() if str(v).upper() != "UNKNOWN"}


def _lock_from_nodes(resources: list, nodes: list) -> None:
    """Re-apply Agent 1 ground-truth fields — LLM must not drift these."""
    node_map = {n["label"]: n for n in nodes if n.get("label")}
    for r in resources:
        node = node_map.get(r.get("label")) or next(
            (n for lbl, n in node_map.items()
             if lbl.lower() in r.get("label", "").lower()
             or r.get("label", "").lower() in lbl.lower()), None)
        if node:
            r["provider"]    = "aws"   # always AWS
            r["type_hint"]   = node.get("type_hint", r.get("type_hint", ""))
            r["connects_to"] = node.get("connects_to", [])
            for k, v in node.get("attrs", {}).items():
                if str(r["attrs"].get(k, "UNKNOWN")).upper() == "UNKNOWN" and str(v).upper() != "UNKNOWN":
                    r["attrs"][k] = v


# ── Question generation ───────────────────────────────────────────────────────
# Fallback pad questions used when YAML templates produce nothing
_PAD_Q = [
    ("environment",      "TYPE",        "[environment] Target environment? (prod/staging/dev) — prod auto-enables HA."),
    ("subnet_visibility","ACCESS",      "[subnet_visibility] Compute in public subnets or private (behind NAT/LB)?"),
    ("vpc_cidr",         "ACCESS",      "[vpc_cidr] VPC CIDR? (e.g. 10.0.0.0/16)"),
    ("iam_role",         "PERMISSIONS", "[iam_role] IAM role for compute? Give ARN or list AWS services needed."),
    ("ingress_cidr",     "ACCESS",      "[ingress_cidr] Inbound CIDR for public-facing resources? (0.0.0.0/0 or office CIDR)"),
    ("backup_retention", "TYPE",        "[backup_retention] Backup retention days for DBs? (e.g. 7 or 30)"),
]


async def _generate_questions(resources: list, missing_attrs: dict) -> list[str]:
    """
    Generate clarification questions for the user.  Called ONCE per run.

    Priority:
    1. YAML-defined questions from resources/<type>/questions.yaml
    2. LLM-generated questions via QUESTION_GEN_PROMPT
    3. Hardcoded _PAD_Q fallbacks

    All questions are collected and returned in a single batch — the user
    is asked everything at once.  No second pass, no re-asking.
    """
    # Step 1: YAML-defined questions for recognised resource types
    yaml_questions: list[dict] = []
    for r in resources:
        tf_type = r.get("tf_type", "")
        label   = r.get("label", "")
        for q in get_questions(tf_type):
            attr    = q.get("attr", "")
            current = r.get("attrs", {}).get(attr, "UNKNOWN")
            if str(current).upper() in ("UNKNOWN", ""):
                yaml_questions.append({
                    "resource_label": label,
                    "attr":           attr,
                    "pillar":         q.get("pillar", "TYPE"),
                    "question":       q.get("question", ""),
                })

    raw = yaml_questions[:10]

    # Step 2: supplement with LLM questions for attrs not covered by YAML
    yaml_covered_attrs = {(q["resource_label"], q["attr"]) for q in raw}
    still_missing = {
        lbl: [a for a in attrs if (lbl, a) not in yaml_covered_attrs]
        for lbl, attrs in missing_attrs.items()
    }
    still_missing = {lbl: attrs for lbl, attrs in still_missing.items() if attrs}

    if still_missing and len(raw) < 10:
        locked  = "; ".join(f"{t}: {', '.join(a)}" for t, a in SECURITY_OVERRIDES.items())
        context = [{
            "label":        r.get("label"),
            "provider":     "aws",
            "tf_type":      r.get("tf_type", ""),
            "connects_to":  r.get("connects_to", []),
            "known_attrs":  {k: v for k, v in r.get("attrs", {}).items() if str(v).upper() != "UNKNOWN"},
            "must_resolve": [{"attr": a, "pillar": _pillar(a)} for a in still_missing.get(r.get("label", ""), [])],
        } for r in resources if still_missing.get(r.get("label", ""))]

        llm_qs: list[dict] = []
        try:
            llm_qs = (await ask_json(
                QUESTION_GEN_SYSTEM_PROMPT,
                QUESTION_GEN_PROMPT.format(
                    context_json=json.dumps(context, indent=2),
                    locked=locked,
                ),
            )).get("questions", [])
        except Exception as e:
            print(f"  [WARN] _generate_questions LLM call failed: {e}")

        for q in llm_qs:
            if (q.get("resource_label"), q.get("attr")) not in yaml_covered_attrs:
                raw.append(q)
                if len(raw) >= 10:
                    break

    # Step 3: fallback pad questions if still empty
    if not raw:
        raw.append({
            "resource_label": "GLOBAL", "attr": "region", "pillar": "TYPE",
            "question": "[region] Which AWS region for all resources? (e.g. us-east-1, eu-west-1)",
        })
        for attr, pillar, q in _PAD_Q:
            if len(raw) >= 8:
                break
            raw.append({"resource_label": "GLOBAL", "attr": attr, "pillar": pillar, "question": q})

    return [
        f"[{q.get('pillar','TYPE')}] [AWS] "
        f"{q.get('resource_label')} | {q.get('attr')}\n     {q.get('question')}"
        for q in raw[:10]
    ]


# ── S2a: Enrichment ───────────────────────────────────────────────────────────

async def agent2_enrichment(state: State) -> dict:
    nodes = state.get("nodes", [])
    if not nodes:
        return {"resources": [], "questions": [], "error": "No nodes received from Agent 1"}

    sec_presets = "; ".join(
        f"{t}: {', '.join(f'{k}={v}' for k, v in a.items())}"
        for t, a in SECURITY_OVERRIDES.items()
    )

    result = await ask_json(
        ENRICHMENT_SYSTEM_PROMPT,
        ENRICHMENT_PROMPT.format(
            providers="aws",
            nodes_json=json.dumps(nodes, indent=2),
            type_table=_TYPE_TABLE,
            sec_presets=sec_presets,
        ),
    )

    resources = result.get("resources", [])
    _normalize_resources(resources)
    _lock_from_nodes(resources, nodes)
    _strip_diagram_annotations(resources)  # remove architectural labels before TF generation
    _apply_security_overrides(resources)

    missing   = _missing(resources)
    questions = await _generate_questions(resources, missing)
    output = {
        "resources": resources,
        "questions": questions,
        "error":     check_enrichment(resources),
    }
    _record(
        "agent2_enrichment",
        {"node_count": len(nodes)},
        {"resource_count": len(resources), "question_count": len(questions), "error": output["error"]},
        output["error"],
    )
    return output


# ── S2b: Q&A merge ───────────────────────────────────────────────────────────

async def agent2_qa_merge(state: State) -> dict:
    """
    Merge user answers into the resource list — called exactly once.

    If the user provided no answers (pressed Enter / skipped), defaults
    from the YAML files are applied automatically.  No re-asking.
    """
    answers   = {k: v for k, v in (state.get("answers") or {}).items() if v and v.strip()}
    resources = state.get("resources", [])
    _normalize_resources(resources)
    _strip_diagram_annotations(resources)  # ensure annotations removed even if Q&A skipped
    _apply_security_overrides(resources)

    if not answers:
        _strip_unknown(resources)
        apply_defaults(resources)   # fill remaining UNKNOWNs from YAML defaults
        output = {"resources": resources, "questions": []}
        _record(
            "agent2_qa_merge",
            {"answers_provided": 0, "note": "no answers — YAML defaults applied"},
            {"resource_count": len(resources)},
            "",
        )
        return output

    locked  = "\n".join(
        f"  {t}: {', '.join(f'{k}={v}' for k, v in a.items())}"
        for t, a in SECURITY_OVERRIDES.items()
    )
    missing = "\n".join(
        f"  {lbl}: {', '.join(a)}"
        for lbl, a in _missing(resources).items()
    ) or "  (none)"

    updated = await ask_json(
        QA_MERGE_SYSTEM_PROMPT,
        QA_MERGE_PROMPT.format(
            resources_json=json.dumps(resources, indent=2),
            answers_json=json.dumps(answers, indent=2),
            missing=missing,
            locked=locked,
        ),
    )

    merged = updated if isinstance(updated, list) else updated.get("resources", resources)
    _normalize_resources(merged)
    _apply_security_overrides(merged)
    _strip_unknown(merged)
    apply_defaults(merged)   # fill any remaining UNKNOWNs from YAML defaults

    # ── Promote name_source to USER for any name the user supplied ─────────────
    # A user answer of "yes", "no", or any typed value counts as USER (= ORANGE).
    answer_values: set[str] = {str(v).strip().lower() for v in answers.values() if v}
    for r in merged:
        rname = str(r.get("name") or "").strip().lower()
        if rname and rname in answer_values:
            r["name_source"] = "USER"

    err = check_unknown_ratio(merged)
    output = {"resources": merged, "questions": [], "error": err}
    _record(
        "agent2_qa_merge",
        {"answers_provided": len(answers)},
        {"resource_count": len(merged), "error": err},
        err,
    )
    return output
