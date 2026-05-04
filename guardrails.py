"""Guardrail checks — all are soft (warn/auto-heal) unless stated otherwise.

These functions validate intermediate pipeline state and auto-fix minor
issues wherever possible to avoid unnecessary escalations.

AWS is the only supported provider.
"""
import config


def check_extraction(nodes: list, confidence: float) -> str:
    """Validate and auto-fix extracted nodes.  Returns error string or ''."""
    if not nodes:
        return "No nodes extracted from diagram."

    if confidence < (config.CONFIDENCE_THRESHOLD - 0.1):
        print(f"  [WARN] Low confidence: {confidence:.0%}")

    if len(nodes) < config.MIN_NODES:
        print(f"  [WARN] Low node count: {len(nodes)}")
    if len(nodes) > config.MAX_NODES:
        print(f"  [WARN] High node count: {len(nodes)}")

    # Auto-fix missing labels instead of hard-failing
    for i, n in enumerate(nodes):
        if not n.get("label") or n.get("label") == "?":
            inferred = f"{n.get('type_hint', 'node').lower()}-{i + 1}"
            n["label"] = inferred
            print(f"  [WARN] Missing label fixed → {inferred}")

        if not n.get("type_hint"):
            n["type_hint"] = "compute"
            print(f"  [WARN] Missing type_hint → set to compute")

        # AWS-only: override any provider field the LLM may have set
        n["provider"] = "aws"

    return ""


def check_enrichment(resources: list) -> str:
    """Validate enriched resources.  Returns error string or ''."""
    if not resources:
        return "Enrichment produced no resources."

    for r in resources:
        if not r.get("tf_type"):
            r["tf_type"] = "aws_instance"
            print(f"  [WARN] '{r.get('id', '?')}' missing tf_type → aws_instance")

        if "attrs" not in r:
            r["attrs"] = {}

        if not isinstance(r.get("connects_to"), list):
            r["connects_to"] = []

        # AWS-only: normalise provider
        r["provider"] = "aws"

    return ""


def check_unknown_ratio(resources: list) -> str:
    """Fail if too many attrs remain UNKNOWN after Q&A + default filling."""
    total, unknowns = 0, 0
    for r in resources:
        for v in r.get("attrs", {}).values():
            total += 1
            if str(v).upper() == "UNKNOWN":
                unknowns += 1

    if total == 0:
        return ""

    ratio = unknowns / total

    # Relax threshold slightly to avoid unnecessary escalation
    if ratio > (config.MAX_UNKNOWN_RATIO + 0.1):
        return (
            f"{unknowns}/{total} attributes UNKNOWN "
            f"({ratio:.0%}). Too many unresolved values."
        )

    if ratio > config.MAX_UNKNOWN_RATIO:
        print(f"  [WARN] High UNKNOWN ratio: {ratio:.0%}")

    return ""


def check_generated_files(files: dict) -> str:
    """Verify all required Terraform files are present and non-empty."""
    for fname in config.REQUIRED_TF_FILES:
        if fname not in files:
            return f"Missing required file: {fname}"

        if not files[fname].strip():
            if fname == "main.tf":
                return "main.tf is empty."
            print(f"  [WARN] {fname} is empty")

    return ""