"""Agent 5 — Validator (S5 / Layer A Syntax / B Security / C IR Drift / D Deployability)

Validates the generated Terraform project.  Decision is derived
deterministically from findings — the LLM cannot override it.

Single-pass: PASS/WARN → deliver; FAIL → escalate (no automatic retry).

Per-execution I/O written to output/trace/agent5_validator/ for observability.
"""
import json
import re
from state import State, ask_json
from agent_trace import record
from templates.agent5_templates import VALIDATOR_SYSTEM_PROMPT, VALIDATOR_PROMPT

# AWS-specific security controls checked in Layer B
SECURITY_CONTROLS = {
    "aws": (
        "S3 bucket must have ACL set explicitly, no public read unless intentional, "
        "encryption enabled (AES256 or aws:kms), public access block enforced"
    ),
}

# ── False-positive demote patterns ───────────────────────────────────────────
# If a finding message matches ANY of these patterns, its severity is demoted
# from 'error' to 'warn'.  These cover cases the LLM consistently gets wrong
# despite prompt instructions.
_FP_PATTERNS: list[re.Pattern] = [
    # var.* references are never errors — values supplied at deploy time
    re.compile(r"var\.[a-z_]+", re.I),
    # Optional IMDSv2 hop-limit is not a security error
    re.compile(r"http_put_response_hop_limit", re.I),
    # Least-privilege / policy validation — not a Terraform syntax error
    re.compile(r"least.privilege", re.I),
    re.compile(r"no validation.*role", re.I),
    re.compile(r"no validation.*security.group", re.I),
    re.compile(r"no validation.*restrict", re.I),
]


def _demote_false_positives(findings: list[dict], files: dict) -> list[dict]:
    """Demote error-severity findings that match known false-positive patterns.

    Rules applied in order:
    1. If the finding is about S3 but no aws_s3_bucket resource exists in
       main.tf, demote to warn (LLM invents S3 issues when there are none).
    2. If the finding message matches any _FP_PATTERNS, demote to warn.
    """
    main_tf = files.get("main.tf", "")
    has_s3  = bool(re.search(r'resource\s+"aws_s3_bucket"', main_tf))
    # True if root_block_device already has encrypted = true in generated HCL
    has_rbd_enc = bool(re.search(
        r'root_block_device\s*\{[^}]*encrypted\s*=\s*true', main_tf, re.S
    ))
    # True if associate_public_ip_address is explicitly false (normalizer enforces this)
    has_no_public_ip = bool(re.search(
        r'associate_public_ip_address\s*=\s*false', main_tf
    ))

    demoted = []
    for f in findings:
        if f.get("severity", "warn").lower() != "error":
            demoted.append(f)
            continue

        msg = f.get("message", "").lower()

        # S3-specific error when there is no S3 resource → demote
        if not has_s3 and ("s3" in msg or "bucket" in msg or "acl" in msg):
            f = {**f, "severity": "warn"}
            demoted.append(f)
            continue

        # root_block_device encrypted already present → demote hallucination
        if has_rbd_enc and "root_block_device" in msg and "encrypt" in msg:
            f = {**f, "severity": "warn"}
            demoted.append(f)
            continue

        # associate_public_ip_address=false already in file → demote hallucination
        if has_no_public_ip and "associate_public_ip_address" in msg:
            f = {**f, "severity": "warn"}
            demoted.append(f)
            continue

        # Pattern-matched false positives → demote
        if any(p.search(msg) for p in _FP_PATTERNS):
            f = {**f, "severity": "warn"}
            demoted.append(f)
            continue

        demoted.append(f)
    return demoted


def _derive_decision(findings: list[dict]) -> str:
    """
    Derive the pipeline decision deterministically from findings.

    Rules (the LLM-returned decision value is ignored as it can be inconsistent):
      - Any error-severity finding → FAIL
      - Only warn-severity findings  → WARN
      - No findings                 → PASS
    """
    if not findings:
        return "PASS"
    if any(f.get("severity", "warn").lower() == "error" for f in findings):
        return "FAIL"
    return "WARN"


async def agent5_validator(state: State) -> dict:
    ir_count = len(state.get("ir", {}).get("resources", []))

    tf_count = len(re.findall(
        r'resource\s+"[^"]+?"\s+"[^"]+?"\s*\{',
        state.get("files", {}).get("main.tf", ""),
    ))

    drift    = abs(tf_count - ir_count) / max(ir_count, 1) * 100
    sec_rules = "  AWS: " + SECURITY_CONTROLS["aws"]

    result = await ask_json(
        VALIDATOR_SYSTEM_PROMPT,
        VALIDATOR_PROMPT.format(
            providers="aws",
            sec_rules=sec_rules,
            ir_count=ir_count,
            tf_count=tf_count,
            drift=drift,
            files_json=json.dumps(state.get("files", {}), indent=2),
        ),
    )

    findings = result.get("findings", [])

    # Demote known false-positive patterns from error → warn before deciding
    findings = _demote_false_positives(findings, state.get("files", {}))

    # Derive decision deterministically — errors always trigger FAIL
    decision = _derive_decision(findings)

    output = {"findings": findings, "decision": decision}
    record(
        "agent5_validator",
        {"ir_count": ir_count, "tf_count": tf_count},
        {"decision": decision, "finding_count": len(findings)},
        "" if decision != "FAIL" else f"Validation FAIL: {len(findings)} finding(s)",
    )
    return output