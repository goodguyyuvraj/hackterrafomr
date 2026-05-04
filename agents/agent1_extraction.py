"""Agent 1 — Extraction (S0-S2)

Analyses the uploaded architecture diagram and extracts every visible
infrastructure node.  AWS is the only supported provider.

Per the spec: execution is single-pass.  Results are written to
output/trace/agent1_extraction/ for observability.
"""
from state import State, ask_json
from guardrails import check_extraction
import config
from agent_trace import record
from templates.agent1_templates import SYSTEM_PROMPT, EXTRACTION_PROMPT

# Valid type_hints for AWS — used for sanitization
_VALID_HINTS: set[str] = {
    "EC2", "S3", "RDS", "VPC", "ALB", "ELB", "Lambda", "EKS",
    "SecurityGroup", "IGW", "NAT", "Route53", "CloudFront",
    "SNS", "SQS", "DynamoDB", "ElastiCache", "Redshift",
}


async def agent1_extraction(state: State) -> dict:
    hint_line = f"User hint: {state['hint']}" if state.get("hint") else ""

    result = await ask_json(
        SYSTEM_PROMPT,
        EXTRACTION_PROMPT.format(
            hint_line=hint_line,
            confidence_threshold=config.CONFIDENCE_THRESHOLD,
        ),
        images=[{"b64": state["image_b64"], "mime": state["image_mime"]}],
    )

    conf  = float(result.get("confidence", 0))
    nodes = result.get("nodes", [])

    # ── Sanitize nodes ────────────────────────────────────────────────────────
    clean: list[dict] = []
    label_set: set[str] = set()

    for n in nodes:
        label     = str(n.get("label", "")).strip().lower().replace(" ", "-")
        type_hint = str(n.get("type_hint", "")).strip()

        # Drop invalid labels and type_hints
        if not label or label in ("?", "unknown") or not type_hint or type_hint.lower() == "unknown":
            continue

        # AWS-only — all nodes are aws regardless of what the LLM says
        provider = "aws"

        # Deduplicate labels
        base, i = label, 1
        while label in label_set:
            label = f"{base}-{i}"; i += 1
        label_set.add(label)

        clean.append({
            "label":       label,
            "provider":    provider,
            "type_hint":   type_hint,
            "connects_to": [
                str(c).strip().lower().replace(" ", "-")
                for c in n.get("connects_to", []) if str(c).strip()
            ],
            "attrs": {k: v for k, v in n.get("attrs", {}).items() if k and str(v).strip()},
        })

    # Fix broken connects_to refs — remove any label not in the extracted set
    label_set = {n["label"] for n in clean}
    for n in clean:
        n["connects_to"] = [c for c in n["connects_to"] if c in label_set]

    error  = check_extraction(clean, conf)
    result = {
        "confidence": conf,
        "nodes":      clean,
        "providers":  ["aws"],      # always AWS
        "error":      error,
    }
    record(
        "agent1_extraction",
        {"image_mime": state["image_mime"]},
        result,
        error,
    )
    return result