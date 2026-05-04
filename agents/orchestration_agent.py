"""Orchestration Agent - S6 Result & Delivery / bundle / escalation report"""
import zipfile
from pathlib import Path
from state import State
from agent_trace import record
import config
import report_generator

async def orchestration_agent(state: State) -> dict:
    """S7 - write files, zip bundle, return bundle path.

    Runs after Agent 6 improvement. Always produces a bundle.
    If decision is still FAIL after Agent 6's best effort, also writes
    ESCALATION.md so the human has a clear review report alongside the files.
    """
    base = Path(state.get("run_dir") or config.OUTPUT_DIR)
    files_dir = base / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in state.get("files", {}).items():
        (files_dir / fname).write_text(content, encoding="utf-8")

    # ── Resource Indexing + Name Coloring report ───────────────────────────────
    md_report, html_report = report_generator.write_reports(
        ir      = state.get("ir", {}),
        answers = state.get("answers"),
        out_dir = base,
    )
    print(f"[REPORT] Resource report written → {md_report.name} + {html_report.name}")

    zip_path = base / "terraform_bundle.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files_dir.iterdir():
            zf.write(f, arcname=f.name)

    # Write escalation report if Agent 6 could not fully resolve all errors
    if state.get("decision", "FAIL") == "FAIL":
        write_escalation_report(state)

    result = {"bundle_path": str(zip_path)}
    record("orchestration_agent",
           {"files": list(state.get("files", {}).keys()), "decision": state.get("decision", "")},
           {"bundle_path": str(zip_path)},
           "")
    return result

def write_escalation_report(state: State) -> None:
    """Write ESCALATION.md and any partial files on validation FAIL."""
    base = Path(state.get("run_dir") or config.OUTPUT_DIR)
    out  = base / "files"
    out.mkdir(parents=True, exist_ok=True)

    # Write whatever HCL files were generated so the engineer has something to work from
    for fname, content in state.get("files", {}).items():
        (out / fname).write_text(content, encoding="utf-8")

    providers = ", ".join(state.get("providers", [])).upper() or "N/A"
    findings  = [f for f in state.get("findings", []) if f.get("severity") == "error"]

    lines = [
        "# Human Escalation Report",
        f"Providers: {providers} | Retries: {state.get('retries', 0)} | Nodes: {len(state.get('nodes', []))}",
        "",
        "## Validation failures",
    ]

    if findings:
        for f in findings:
            prov = f.get("provider", "")
            tag  = f" [{prov.upper()}]" if prov else ""
            lines.append(f"- [Layer {f['layer']}]{tag} {f['message']} ({f.get('file', '')})")
    else:
        lines.append("No error-level findings recorded. Check warn-level findings below.")
        for f in state.get("findings", []):
            prov = f.get("provider", "")
            tag  = f" [{prov.upper()}]" if prov else ""
            lines.append(f"- [Layer {f['layer']}]{tag} {f['severity'].upper()}: {f['message']}")

    lines += [
        "",
        "## Recommended actions",
        "1. Review and fix the HCL files in this folder.",
        "2. Run terraform validate and terraform fmt locally.",
        "3. Fix all Layer B security findings before deploying.",
        f"Validation failed — single-pass pipeline, no automatic retries.",
    ]

    report_path = out / "ESCALATION.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    # Always print to console so user sees it even if file path is confusing
    print(f"\n[ESCALATION REPORT] Written to: {report_path.resolve()}")
    print("-" * 60)
    for line in lines:
        print(line)
    print("-" * 60)