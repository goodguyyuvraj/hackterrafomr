"""Agent 4 — Generator (S4)

Generates a complete Terraform project from the normalized IR.
One LLM call per resource block (main.tf), then one call per auxiliary file.

Single-pass — if validation fails (agent5 returns FAIL), the pipeline
stops and writes an escalation report.  No automatic retries.

Per-execution I/O written to output/trace/agent4_generator/ for observability.
"""
import json
from state import State, ask
from guardrails import check_generated_files
from agent_trace import record
from templates.agent4_templates import (
    RESOURCE_BLOCK_SYSTEM_PROMPT, RESOURCE_BLOCK_PROMPT,
    FILE_GEN_SYSTEM_PROMPT, FILE_GEN_PROMPT,
)

# AWS backend type
BACKEND_HINT = "s3"

# Attrs that must be written as literal HCL values — never as var.* references.
# These are security controls that must not be variable-ized.
LITERAL_ATTRS: dict[str, dict] = {
    "aws_s3_bucket": {
        "acl":         '"private"',
        "force_destroy": "false",
    },
    "aws_s3_bucket_server_side_encryption_configuration": {
        "rule": '{\n    apply_server_side_encryption_by_default {\n      sse_algorithm = "AES256"\n    }\n  }',
    },
    "aws_s3_bucket_public_access_block": {
        "block_public_acls":       "true",
        "block_public_policy":     "true",
        "ignore_public_acls":      "true",
        "restrict_public_buckets": "true",
    },
    "aws_db_instance": {
        "storage_encrypted":          "true",
        "publicly_accessible":        "false",
        "deletion_protection":        "true",
        "skip_final_snapshot":        "false",
        "auto_minor_version_upgrade": "true",
    },
}


def _literal_block(tf_type: str) -> str:
    """Return literal HCL lines to append to a resource block."""
    lits = LITERAL_ATTRS.get(tf_type, {})
    if not lits:
        return ""
    lines = ["  # security-required (hardcoded, not variable-ized)"]
    for k, v in lits.items():
        lines.append(f"  {k} = {v}")
    return "\n" + "\n".join(lines)


def _findings_for_resource(findings: list[dict], tf_type: str, res_name: str) -> list[dict]:
    """
    Return only the findings that target this specific resource.

    Matching order:
      1. Exact match on agent5's resource_name field.
      2. Keyword scan across message + file fields (fallback).
    """
    keywords = {tf_type.lower(), res_name.lower()}
    result = []
    for f in findings:
        rn = (f.get("resource_name") or "").lower()
        if rn:
            if rn in (
                f"{tf_type}.{res_name}".lower(),
                tf_type.lower(),
                res_name.lower(),
            ):
                result.append(f)
                continue
        msg  = f.get("message", "").lower()
        file = f.get("file",    "").lower()
        if any(kw in msg or kw in file for kw in keywords):
            result.append(f)
    return result


def _fix_note(scoped: list[dict], target: str) -> str:
    """Format a tightly scoped fix instruction for a single resource or file."""
    if not scoped:
        return ""

    errors = [f for f in scoped if f.get("severity") == "error"]
    warns  = [f for f in scoped if f.get("severity") == "warn"]

    lines = [
        f"\n\n### FIX REQUIRED for {target} ###",
        "Address every item below. ERRORS must be fixed; WARNINGS should be fixed.",
        "Do NOT change anything in this block that is not listed here.",
    ]
    if errors:
        lines.append("ERRORS (must fix — caused validation FAIL):")
        for f in errors:
            lines.append(f"  [Layer {f.get('layer')}][ERROR] {f.get('message', '')}")
    if warns:
        lines.append("WARNINGS (should fix):")
        for f in warns:
            lines.append(f"  [Layer {f.get('layer')}][WARN]  {f.get('message', '')}")
    lines.append("### END FIX REQUIRED ###")
    return "\n".join(lines)


async def _gen_resource_block(
    resource: dict,
    context: str,
    findings: list[dict] | None = None,
) -> str:
    """Generate one complete resource block then append any literal security attrs."""
    tf_type  = resource.get("tf_type", "")
    res_name = resource.get("name", resource.get("id", "main"))
    attrs    = {
        k: v for k, v in resource.get("attrs", {}).items()
        if str(v).upper() not in ("UNKNOWN", "")
        and k not in LITERAL_ATTRS.get(tf_type, {})
    }

    scoped = _findings_for_resource(findings or [], tf_type, res_name)

    block = await ask(
        RESOURCE_BLOCK_SYSTEM_PROMPT,
        RESOURCE_BLOCK_PROMPT.format(
            context=context + _fix_note(scoped, f'resource "{tf_type}" "{res_name}"'),
            tf_type=tf_type,
            res_name=res_name,
            attrs_json=json.dumps(attrs),
            depends_on=resource.get("depends_on", []),
            literal_keys=list(LITERAL_ATTRS.get(tf_type, {}).keys()),
            sensitive_attrs=resource.get("sensitive_attrs", []),
        ),
    )

    block = block.strip()
    if block.endswith("}"):
        block = block[:-1].rstrip()
        block += _literal_block(tf_type)
        block += "\n}"

    return block


async def _gen_file(
    fname: str,
    instruction: str,
    context: str,
    findings: list[dict] | None = None,
) -> str:
    """Generate a single auxiliary file with findings scoped to this file only."""
    scoped = [f for f in (findings or []) if f.get("file") == fname]
    return await ask(
        FILE_GEN_SYSTEM_PROMPT.format(fname=fname),
        FILE_GEN_PROMPT.format(
            context=context + _fix_note(scoped, fname),
            fname=fname,
            instruction=instruction,
        ),
    )


async def agent4_generator(state: State) -> dict:
    ir        = state.get("ir", {})
    resources = ir.get("resources", [])

    # Snapshot findings from a previous run (if this is a re-run after FAIL).
    # Findings are cleared on return so agent5 evaluates genuinely fresh output.
    findings = state.get("findings") or []

    error_count = sum(1 for f in findings if f.get("severity") == "error")
    warn_count  = sum(1 for f in findings if f.get("severity") == "warn")

    retry_header = ""
    if findings:
        retry_header = (
            f"\n\n# ── RETRY PASS ──────────────────────────────────────────\n"
            f"# {error_count} ERROR(s) and {warn_count} WARN(s) must be fixed.\n"
            f"# Each resource block and file below carries its own FIX REQUIRED\n"
            f"# section listing only the issues that apply to THAT block/file.\n"
            f"# Do NOT regress any block that has no FIX REQUIRED section.\n"
            f"# ─────────────────────────────────────────────────────────"
        )

    context = (
        f"AWS infrastructure\n"
        f"Resources: {json.dumps(resources, indent=2)}"
        f"{retry_header}\n"
        f"Rules: 2-space indent. Use var.* for configurable values. "
        f"No hardcoded secrets. No sensitive values in terraform.tfvars."
    )

    # main.tf — one LLM call per resource, each with its own scoped fix note
    # Guard 1: skip UNKNOWN/empty tf_type — LLM refuses them and emits prose not HCL
    # Guard 2: deduplicate by (tf_type, name) — same node appearing twice in IR
    seen_blocks: set[tuple[str, str]] = set()
    resource_blocks: list[str] = []
    for r in resources:
        tf_type  = (r.get("tf_type") or "").strip()
        res_name = (r.get("name") or r.get("id") or "main").strip()
        if not tf_type or tf_type.upper() == "UNKNOWN":
            continue
        key = (tf_type, res_name)
        if key in seen_blocks:
            continue
        seen_blocks.add(key)
        block = await _gen_resource_block(r, context, findings)
        resource_blocks.append(block.strip())
    main_tf = "\n\n".join(resource_blocks)

    other_files = {
        "variables.tf":     "All input variable declarations with type, description, and safe default.",
        "outputs.tf":       "Output value for every major resource: id, name, endpoint, arn.",
        "locals.tf":        "Local values for tags, naming prefix, and environment label.",
        "providers.tf":     f"terraform required_version and required_providers for AWS. Pin with ~>.",
        "data.tf":          "Data sources only. If none needed write: # No data sources required",
        "backend.tf":       f"Single S3 backend block. Use placeholder names.",
        "terraform.tfvars": "Non-sensitive example values only. No passwords, keys, or secrets.",
        "README.md":        "# AWS Infrastructure\nList resources, providers, and usage commands.",
    }

    files = {"main.tf": main_tf}
    for fname, instruction in other_files.items():
        files[fname] = await _gen_file(fname, instruction, context, findings)

    guardrail_error = check_generated_files(files)

    output = {
        "files":    files,
        "retries":  state.get("retries", 0) + (1 if findings else 0),
        # Clear consumed findings so agent5 evaluates genuinely fresh output
        "findings": [],
        "error":    guardrail_error,
    }
    record(
        "agent4_generator",
        {"resource_count": len(resources), "is_retry": bool(findings)},
        {"files_generated": list(files.keys()), "error": guardrail_error},
        guardrail_error,
    )
    return output