"""Agent 6 — Improver (post-validation hardening)

Takes Agent 5 findings + generated Terraform files, uses the LLM to fix all
errors and harden the configuration, then applies deterministic Python-level
safety patches.

Principle of Least Privilege is enforced for every attribute that was not
explicitly specified in the original diagram.

A comprehensive IMPROVEMENT_REPORT.md is written to the run-scoped trace
folder (output/<run>/trace/agent6_improver/) documenting every change,
assumption, and remaining risk — providing full audit traceability.

Always routes to orchestration_agent regardless of outcome.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from state import State, ask_json
from agent_trace import record
import config
from templates.agent6_templates import IMPROVER_SYSTEM_PROMPT, IMPROVER_PROMPT


# ── Python-level safety patches ──────────────────────────────────────────────
# Applied deterministically AFTER the LLM, so these controls can never be
# weakened by an LLM hallucination.

_KMS_BLOCK_RE = re.compile(
    r'(apply_server_side_encryption_by_default\s*\{[^}]*?)("aws:kms")([^}]*?\})',
    re.S,
)
_KMS_KEY_RE        = re.compile(r'kms_master_key_id', re.I)
_PUBLIC_IP_RE      = re.compile(r'(associate_public_ip_address\s*=\s*)true', re.I)
_RDS_PUBLIC_RE     = re.compile(r'(publicly_accessible\s*=\s*)true', re.I)
_WILDCARD_ACTION_RE = re.compile(r'"Action"\s*:\s*"\*"', re.I)


def _patch_s3_kms(main_tf: str) -> tuple[str, list[str]]:
    """Downgrade aws:kms → AES256 when no kms_master_key_id is present."""
    notes: list[str] = []

    def _sub(m: re.Match) -> str:
        block = m.group(0)
        if not _KMS_KEY_RE.search(block):
            fixed = block.replace('"aws:kms"', '"AES256"')
            fixed += "  # [Agent6-Patch] aws:kms downgraded to AES256 — no KMS key ARN available"
            notes.append(
                "S3 sse_algorithm: aws:kms → AES256 (no kms_master_key_id found in block)"
            )
            return fixed
        return block

    return _KMS_BLOCK_RE.sub(_sub, main_tf), notes


def _patch_public_ip(main_tf: str) -> tuple[str, list[str]]:
    """Force associate_public_ip_address = false on all EC2 instances."""
    count = len(_PUBLIC_IP_RE.findall(main_tf))
    if not count:
        return main_tf, []
    patched = _PUBLIC_IP_RE.sub(
        r"\1false  # [Agent6-Patch] public IP disabled — least privilege", main_tf
    )
    return patched, [f"EC2 associate_public_ip_address forced → false ({count} occurrence(s))"]


def _patch_rds_public(main_tf: str) -> tuple[str, list[str]]:
    """Force publicly_accessible = false on all RDS instances."""
    count = len(_RDS_PUBLIC_RE.findall(main_tf))
    if not count:
        return main_tf, []
    patched = _RDS_PUBLIC_RE.sub(
        r"\1false  # [Agent6-Patch] RDS public access disabled — least privilege", main_tf
    )
    return patched, [f"RDS publicly_accessible forced → false ({count} occurrence(s))"]


def _apply_python_patches(files: dict) -> tuple[dict, list[str]]:
    """Run all deterministic safety patches. Returns (patched_files, patch_notes)."""
    patched = dict(files)
    notes: list[str] = []

    main_tf = patched.get("main.tf", "")
    main_tf, n1 = _patch_s3_kms(main_tf)
    main_tf, n2 = _patch_public_ip(main_tf)
    main_tf, n3 = _patch_rds_public(main_tf)
    patched["main.tf"] = main_tf
    notes.extend(n1 + n2 + n3)

    return patched, notes


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt_findings_for_prompt(findings: list[dict], severity: str) -> str:
    items = [f for f in findings if f.get("severity", "").lower() == severity]
    if not items:
        return f"  (none)"
    return "\n".join(
        f"  [{i+1}] Layer {f.get('layer','?')} | {f.get('file','?')} | {f.get('message','')}"
        for i, f in enumerate(items)
    )


def _count(findings: list[dict], severity: str) -> int:
    return sum(1 for f in findings if f.get("severity", "").lower() == severity)


# ── Report builder ────────────────────────────────────────────────────────────

def _build_report(
    run_name: str,
    original_decision: str,
    final_decision: str,
    original_findings: list[dict],
    changes: list[dict],
    unfixable: list[dict],
    remaining_warnings: list[dict],
    python_patches: list[str],
    original_files: dict,
    improved_files: dict,
) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    errors_orig  = _count(original_findings, "error")
    warns_orig   = _count(original_findings, "warn")
    errors_fixed = sum(1 for c in changes if c.get("category") == "error_fix")
    warns_fixed  = sum(1 for c in changes if c.get("category") == "warn_fix")
    assumptions  = [c for c in changes if c.get("category") == "assumption"]
    hardening    = [c for c in changes if c.get("category") == "hardening"]
    files_touched = sorted(set(c.get("file", "") for c in changes))

    lines: list[str] = []

    # ── Header ────────────────────────────────────────────────────────────────
    lines += [
        "# Agent 6 — Terraform Improvement Report",
        f"Run: `{run_name}`  |  Generated: {ts}",
        "",
        "---",
        "",
    ]

    # ── 1. Executive Summary ──────────────────────────────────────────────────
    lines += [
        "## 1. Executive Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Original Agent 5 Decision | **{original_decision}** |",
        f"| Final Decision After Improvement | **{final_decision}** |",
        f"| Errors found | {errors_orig} |",
        f"| Errors fixed by Agent 6 | {errors_fixed} |",
        f"| Errors unfixable (human review needed) | {len(unfixable)} |",
        f"| Warnings found | {warns_orig} |",
        f"| Warnings fixed | {warns_fixed} |",
        f"| Assumptions made (least-privilege defaults) | {len(assumptions)} |",
        f"| Hardening changes applied | {len(hardening)} |",
        f"| Python safety patches applied | {len(python_patches)} |",
        f"| Files modified | {len(files_touched)} — {', '.join(files_touched) or 'none'} |",
        "",
        "> **Principle of Least Privilege**: Every attribute absent from the architecture",
        "> diagram was filled with the most restrictive AWS-safe default rather than",
        "> an open/permissive value.",
        "",
        "---",
        "",
    ]

    # ── 2. Original Agent 5 Findings ─────────────────────────────────────────
    lines += [
        "## 2. Original Agent 5 Findings",
        "",
    ]
    if not original_findings:
        lines += ["_No findings from Agent 5._", ""]
    else:
        for severity in ("error", "warn"):
            label = "### 🔴 Errors (must fix)" if severity == "error" else "### 🟡 Warnings (should fix)"
            items = [f for f in original_findings if f.get("severity", "").lower() == severity]
            lines.append(label)
            lines.append("")
            if not items:
                lines += [f"_(no {severity} findings)_", ""]
            else:
                for f in items:
                    lines += [
                        f"- **Layer {f.get('layer','?')}** | `{f.get('file','?')}`",
                        f"  {f.get('message','')}",
                        "",
                    ]
    lines += ["---", ""]

    # ── 3. Changes Made by Agent 6 ───────────────────────────────────────────
    lines += [
        "## 3. Changes Made by Agent 6",
        "",
    ]
    if not changes:
        lines += ["_No changes recorded._", ""]
    else:
        category_order = [
            ("error_fix",  "🔧 Error Fixes"),
            ("warn_fix",   "🔨 Warning Fixes"),
            ("assumption", "🔵 Assumptions — Least-Privilege Defaults Applied"),
            ("hardening",  "🛡️  Hardening Changes"),
        ]
        for cat, heading in category_order:
            items = [c for c in changes if c.get("category") == cat]
            if not items:
                continue
            lines += [f"### {heading}", ""]
            for c in items:
                lines += [
                    f"- **`{c.get('resource','?')}`** in `{c.get('file','?')}`",
                    f"  - *Was*: {c.get('original', 'N/A')}",
                    f"  - *Applied*: {c.get('applied', 'N/A')}",
                ]
                if c.get("assumption"):
                    lines.append(f"  - *Assumption*: {c['assumption']}")
                lines.append("")

    lines += ["---", ""]

    # ── 4. Assumptions (Least Privilege) ─────────────────────────────────────
    lines += [
        "## 4. Assumptions — Principle of Least Privilege",
        "",
        "The following attributes were **not specified** in the architecture diagram.",
        "Agent 6 applied the most restrictive AWS-safe default for each.",
        "",
    ]
    if not assumptions:
        lines += ["_No assumptions were needed — all required attributes were present._", ""]
    else:
        lines += [
            "| Resource | Attribute / Issue | Default Applied | Rationale |",
            "|----------|------------------|-----------------|-----------|",
        ]
        for c in assumptions:
            res  = c.get("resource", "?")
            orig = c.get("original", "")
            app  = c.get("applied", "")
            asmp = c.get("assumption") or "Least-privilege default selected"
            lines.append(f"| `{res}` | {orig} | {app} | {asmp} |")
        lines += [""]
    lines += ["---", ""]

    # ── 5. Python Safety Patches ─────────────────────────────────────────────
    lines += [
        "## 5. Deterministic Python Safety Patches",
        "",
        "These patches are applied by Python code **after** the LLM improvement,",
        "so they cannot be overridden or weakened by any LLM output.",
        "",
    ]
    if not python_patches:
        lines += ["_No Python patches were needed._", ""]
    else:
        for p in python_patches:
            lines.append(f"- {p}")
        lines.append("")
    lines += [
        "**Patch catalogue** (always checked on every run):",
        "",
        "| Patch | Rule |",
        "|-------|------|",
        "| S3 KMS downgrade | If `sse_algorithm = \"aws:kms\"` but no `kms_master_key_id` found in the same block → downgrade to `AES256` to prevent deployment failure |",
        "| EC2 public IP | `associate_public_ip_address = true` → forced `false` |",
        "| RDS public access | `publicly_accessible = true` → forced `false` |",
        "",
        "---",
        "",
    ]

    # ── 6. Unfixable Issues ───────────────────────────────────────────────────
    lines += [
        "## 6. Unfixable Issues — Human Review Required",
        "",
    ]
    if not unfixable:
        lines += ["_All issues were resolved automatically. No human intervention required._", ""]
    else:
        lines += [
            "> ⚠️  The items below could **not** be fixed automatically.",
            "> A human engineer must address each one before deploying.",
            "",
        ]
        for i, u in enumerate(unfixable, 1):
            lines += [
                f"### Issue {i}: `{u.get('resource','?')}` in `{u.get('file','?')}`",
                "",
                f"**Severity**: {u.get('severity','?').upper()}",
                f"",
                f"**Issue**: {u.get('issue','')}",
                f"",
                f"**Why it cannot be auto-fixed**: {u.get('reason','')}",
                f"",
                f"**Required human action**: {u.get('human_action','')}",
                "",
            ]
    lines += ["---", ""]

    # ── 7. Remaining Warnings ─────────────────────────────────────────────────
    lines += [
        "## 7. Remaining Warnings After Improvement",
        "",
    ]
    if not remaining_warnings:
        lines += ["_No warnings remain after improvement._", ""]
    else:
        for w in remaining_warnings:
            lines += [
                f"- **`{w.get('resource','?')}`**: {w.get('message','')}",
                f"  *Rationale*: {w.get('rationale','')}",
                "",
            ]
    lines += ["---", ""]

    # ── 8. Missing Information Summary ───────────────────────────────────────
    lines += [
        "## 8. Missing Information — What the Diagram Did Not Provide",
        "",
        "The following information was absent from the architecture diagram.",
        "Secure defaults were applied; review before deploying to production.",
        "",
    ]
    missing_info: list[str] = []
    for c in assumptions:
        missing_info.append(
            f"- **{c.get('resource','?')}**: `{c.get('original','?')}` was not specified — "
            f"applied: _{c.get('applied','?')}_"
        )
    for p in python_patches:
        missing_info.append(f"- **Python patch**: {p}")
    if missing_info:
        lines.extend(missing_info)
    else:
        lines.append("_No missing information detected._")
    lines += ["", "---", ""]

    # ── 9. Pre-Deploy Checklist ───────────────────────────────────────────────
    lines += [
        "## 9. Pre-Deploy Security Checklist",
        "",
        "Before running `terraform apply`, verify each item below:",
        "",
        "- [ ] All `var.*` references are supplied in `terraform.tfvars` or via env vars",
        "- [ ] No plaintext secrets in any `.tf` or `.tfvars` file",
        "- [ ] S3 backend bucket and DynamoDB lock table exist in your AWS account",
        "- [ ] IAM role used to deploy has only the minimum permissions needed",
        "- [ ] Security group ingress rules are scoped to known CIDRs (not 0.0.0.0/0)",
        "- [ ] All `[Agent6-Assumption]` comments reviewed and values confirmed",
        "- [ ] All unfixable issues in Section 6 have been manually resolved",
        "- [ ] `terraform validate` passes locally",
        "- [ ] `terraform plan` output reviewed before applying",
        "",
        "---",
        "",
        "_Report generated by TerraformCodeGenerator Agent 6 — Improver_",
    ]

    return "\n".join(lines)


# ── Agent entry point ─────────────────────────────────────────────────────────

async def agent6_improver(state: State) -> dict:
    """S6-Improve — fix Agent 5 findings and harden all Terraform files."""
    original_findings: list[dict] = state.get("findings", [])
    original_files:    dict       = state.get("files", {})
    original_decision: str        = state.get("decision", "FAIL")
    run_dir: str                  = state.get("run_dir", "") or config.OUTPUT_DIR
    run_name = Path(run_dir).name or "unknown"

    errors = [f for f in original_findings if f.get("severity", "").lower() == "error"]
    warns  = [f for f in original_findings if f.get("severity", "").lower() == "warn"]

    # ── LLM improvement call ──────────────────────────────────────────────────
    llm_result: dict = {}
    llm_error  = ""
    try:
        llm_result = await ask_json(
            IMPROVER_SYSTEM_PROMPT,
            IMPROVER_PROMPT.format(
                decision       = original_decision,
                finding_count  = len(original_findings),
                error_count    = len(errors),
                warn_count     = len(warns),
                error_findings = _fmt_findings_for_prompt(original_findings, "error"),
                warn_findings  = _fmt_findings_for_prompt(original_findings, "warn"),
                files_json     = json.dumps(original_files, indent=2),
            ),
        )
    except Exception as exc:
        llm_error = str(exc)
        print(f"  [Agent6 WARN] LLM call failed: {exc}")

    # Extract LLM-produced data (safe defaults on failure)
    llm_files     = llm_result.get("files", {}) if isinstance(llm_result, dict) else {}
    changes       = llm_result.get("changes", []) if isinstance(llm_result, dict) else []
    unfixable     = llm_result.get("unfixable", []) if isinstance(llm_result, dict) else []
    remaining_w   = llm_result.get("remaining_warnings", []) if isinstance(llm_result, dict) else []

    # Merge: start from original files, overlay LLM-improved files
    improved_files = dict(original_files)
    improved_files.update(llm_files)

    # ── Python safety patches (always applied) ────────────────────────────────
    improved_files, python_patches = _apply_python_patches(improved_files)

    # ── Re-derive decision ────────────────────────────────────────────────────
    # If the LLM fixed all errors and no unfixable errors remain → upgrade to WARN
    has_unfixable_errors = any(
        u.get("severity", "").lower() == "error" for u in unfixable
    )
    if original_decision == "FAIL" and not has_unfixable_errors and not llm_error:
        final_decision = "WARN"  # errors addressed; cannot guarantee PASS without real validate
    else:
        final_decision = original_decision

    # ── Write IMPROVEMENT_REPORT.md to trace ──────────────────────────────────
    trace_dir = Path(run_dir) / "trace" / "agent6_improver"
    trace_dir.mkdir(parents=True, exist_ok=True)

    report = _build_report(
        run_name          = run_name,
        original_decision = original_decision,
        final_decision    = final_decision,
        original_findings = original_findings,
        changes           = changes,
        unfixable         = unfixable,
        remaining_warnings= remaining_w,
        python_patches    = python_patches,
        original_files    = original_files,
        improved_files    = improved_files,
    )
    (trace_dir / "IMPROVEMENT_REPORT.md").write_text(report, encoding="utf-8")

    # ── Agent trace (input / output summary) ─────────────────────────────────
    record(
        "agent6_improver",
        {
            "original_decision": original_decision,
            "error_count":       len(errors),
            "warn_count":        len(warns),
            "files_input":       list(original_files.keys()),
        },
        {
            "final_decision":    final_decision,
            "files_improved":    list(llm_files.keys()),
            "changes_count":     len(changes),
            "unfixable_count":   len(unfixable),
            "python_patches":    python_patches,
            "llm_error":         llm_error,
        },
        llm_error,
    )

    return {
        "files":    improved_files,
        "decision": final_decision,
        # Clear findings — they were consumed; orchestration gets a clean slate
        "findings": [],
    }
