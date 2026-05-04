"""Resource Indexing + Name Coloring Report Generator

Generates a structured Terraform Architecture Report from the IR produced by
Agent 3.  Follows the strict canonical format from the prompt spec:

    ## EC2 Instances (3)

    ### EC2-01
    Name: web-server     [🟩 IMAGE]

    ### EC2-02
    Name: app-server     [🟧 USER]

    ### EC2-03
    Name: ec2_instance_3 [🟨 DEFAULT]

Rules (hard):
  1. Index always appears first — structural only, no color.
  2. Name appears after the index.
  3. Color ONLY the value badge, never the label or index heading.
  4. Name source logic:
       IMAGE   → name derived from the diagram label (Agent 1 ground-truth)
       DEFAULT → system/YAML-generated, no user input
       USER    → user typed OR answered Yes/No in Q&A
       AUTO    → LLM-invented without user/template/diagram basis
  5. User Yes/No answer = USER = ORANGE.
  6. No extra explanations in the output body.
"""
from __future__ import annotations
from pathlib import Path

# ── Name source → display badge ───────────────────────────────────────────────
_SOURCE_BADGE: dict[str, str] = {
    "IMAGE":   "🟩 IMAGE",
    "DEFAULT": "🟨 DEFAULT",
    "USER":    "🟧 USER",
    "AUTO":    "🟥 AUTO",
}

# ── type_hint → friendly plural heading ───────────────────────────────────────
_TF_TYPE_HEADING: dict[str, str] = {
    "aws_instance":                        "EC2 Instance",
    "aws_db_instance":                     "RDS Instance",
    "aws_rds_cluster":                     "RDS Cluster",
    "aws_s3_bucket":                       "S3 Bucket",
    "aws_lb":                              "Load Balancer",
    "aws_lambda_function":                 "Lambda Function",
    "aws_eks_cluster":                     "EKS Cluster",
    "aws_vpc":                             "VPC",
    "aws_security_group":                  "Security Group",
    "aws_cloudfront_distribution":         "CloudFront Distribution",
    "aws_iam_role":                        "IAM Role",
    "aws_iam_policy":                      "IAM Policy",
    "aws_kms_key":                         "KMS Key",
    "aws_sqs_queue":                       "SQS Queue",
    "aws_sns_topic":                       "SNS Topic",
    "aws_dynamodb_table":                  "DynamoDB Table",
    "aws_elasticache_replication_group":   "ElastiCache Replication Group",
    "aws_opensearch_domain":               "OpenSearch Domain",
    "aws_flow_log":                        "VPC Flow Log",
    "aws_cloudtrail":                      "CloudTrail",
    "aws_ebs_volume":                      "EBS Volume",
    "aws_efs_file_system":                 "EFS File System",
    "aws_s3_bucket_public_access_block":   "S3 Public-Access Block",
    "aws_s3_bucket_versioning":            "S3 Versioning Config",
    "aws_s3_bucket_server_side_encryption_configuration": "S3 SSE Config",
}

# Short prefix used in index labels (e.g. "EC2-01", "SG-02")
_TF_TYPE_PREFIX: dict[str, str] = {
    "aws_instance":                        "EC2",
    "aws_db_instance":                     "RDS",
    "aws_rds_cluster":                     "RDS-CLUSTER",
    "aws_s3_bucket":                       "S3",
    "aws_lb":                              "ALB",
    "aws_lambda_function":                 "LAMBDA",
    "aws_eks_cluster":                     "EKS",
    "aws_vpc":                             "VPC",
    "aws_security_group":                  "SG",
    "aws_cloudfront_distribution":         "CF",
    "aws_iam_role":                        "IAM-ROLE",
    "aws_iam_policy":                      "IAM-POLICY",
    "aws_kms_key":                         "KMS",
    "aws_sqs_queue":                       "SQS",
    "aws_sns_topic":                       "SNS",
    "aws_dynamodb_table":                  "DYNAMO",
    "aws_elasticache_replication_group":   "ELASTICACHE",
    "aws_opensearch_domain":               "OPENSEARCH",
    "aws_flow_log":                        "FLOW-LOG",
    "aws_cloudtrail":                      "TRAIL",
    "aws_ebs_volume":                      "EBS",
    "aws_efs_file_system":                 "EFS",
    "aws_s3_bucket_public_access_block":   "S3-PAB",
    "aws_s3_bucket_versioning":            "S3-VER",
    "aws_s3_bucket_server_side_encryption_configuration": "S3-SSE",
}


def _plural(heading: str) -> str:
    """Simple English pluralisation for group headings."""
    if heading.endswith("y") and not heading.endswith("ay"):
        return heading[:-1] + "ies"
    if heading.endswith(("s", "x", "z", "sh", "ch")):
        return heading + "es"
    return heading + "s"


def _heading(tf_type: str) -> str:
    base = _TF_TYPE_HEADING.get(tf_type) or tf_type.replace("aws_", "").replace("_", " ").title()
    return _plural(base)


def _prefix(tf_type: str) -> str:
    return _TF_TYPE_PREFIX.get(tf_type, tf_type.replace("aws_", "").upper()[:8])


def _badge(source: str) -> str:
    return _SOURCE_BADGE.get(source.upper(), "🟥 AUTO")


# ── Core report builder ───────────────────────────────────────────────────────

def build_report(ir: dict, answers: dict | None = None) -> str:
    """Build the canonical Resource Indexing + Name Coloring report.

    Args:
        ir:      The normalized IR dict from Agent 3 (state["ir"]).
        answers: The user's Q&A answer dict from S2b (state["answers"]).
                 Used only to detect whether a name came from user input.

    Returns:
        A markdown string ready to be written to RESOURCE_REPORT.md.
    """
    resources: list[dict] = ir.get("resources", [])
    user_answers: dict = answers or {}

    # ── Group resources by tf_type (preserve insertion order) ─────────────────
    groups: dict[str, list[dict]] = {}
    for r in resources:
        tf = r.get("tf_type", "unknown")
        groups.setdefault(tf, []).append(r)

    if not groups:
        return "# Terraform Architecture Report\n\n_No resources found in IR._\n"

    lines: list[str] = [
        "# Terraform Architecture Report",
        "",
        "> Generated by TFGen — Resource Indexing + Name Coloring",
        "> Color key: 🟩 IMAGE (from diagram) | 🟨 DEFAULT (system/YAML) | 🟧 USER (user input) | 🟥 AUTO (LLM-invented)",
        "",
    ]

    for tf_type, group in groups.items():
        count   = len(group)
        prefix  = _prefix(tf_type)
        heading = _heading(tf_type)

        # ── Group header (indexing, no color) ─────────────────────────────────
        lines.append(f"## {heading} ({count})")
        lines.append("")

        for i, r in enumerate(group, start=1):
            index_label = f"{prefix}-{i:02d}"
            name        = r.get("name") or r.get("label") or r.get("id") or "unnamed"
            source      = _resolve_name_source(r, name, user_answers)
            badge       = _badge(source)

            # ── Resource entry (index first, then Name with colored value) ────
            lines.append(f"### {index_label}")
            lines.append(f"Name: {name}  [{badge}]")
            lines.append("")

    return "\n".join(lines)


# ── Name source resolution ────────────────────────────────────────────────────

def _resolve_name_source(resource: dict, name: str, user_answers: dict) -> str:
    """Determine the color source for a resource's name.

    Priority order (first match wins):
    1. Explicit ``name_source`` tag already on the resource (set by Agent 3).
    2. Name matches a user answer value → USER.
    3. Name matches the original diagram label (lowercased/snake) → IMAGE.
    4. Name appears in ``inferred_defaults`` → DEFAULT.
    5. Fallback → AUTO.
    """
    # 1. Agent 3 tagged it explicitly
    explicit = resource.get("name_source", "").upper()
    if explicit in _SOURCE_BADGE:
        return explicit

    name_lower = name.lower()

    # 2. User supplied a value matching this name during Q&A
    if user_answers:
        for val in user_answers.values():
            if str(val).strip().lower() == name_lower:
                return "USER"

    # 3. Name derives from the image label
    label = (resource.get("label") or "").lower().replace("-", "_").replace(" ", "_")
    if label and (name_lower == label or name_lower.startswith(label)):
        return "IMAGE"

    # 4. Name is a system/YAML-generated default
    inferred = resource.get("inferred_defaults", {})
    if "name" in inferred:
        return "DEFAULT"

    # 5. LLM invented it with no user/template/diagram basis
    return "AUTO"


# ── HTML variant (for PDF-ready output) ───────────────────────────────────────

# ── Key settings to surface per resource type ────────────────────────────────
# Maps tf_type → list of (attr_key, friendly_label) pairs shown in the
# Settings section.  Only attrs that exist on the resource are shown.
_SETTINGS_KEYS: dict[str, list[tuple[str, str]]] = {
    "aws_instance": [
        ("instance_type",               "Instance Type"),
        ("ami",                          "AMI"),
        ("associate_public_ip_address",  "Public IP"),
        ("monitoring",                   "Monitoring"),
        ("ebs_optimized",               "EBS Optimized"),
        ("metadata_http_tokens",         "IMDSv2"),
    ],
    "aws_db_instance": [
        ("engine",              "Engine"),
        ("engine_version",      "Version"),
        ("instance_class",      "Instance Class"),
        ("allocated_storage",   "Storage (GB)"),
        ("storage_encrypted",   "Encrypted"),
        ("multi_az",            "Multi-AZ"),
        ("deletion_protection", "Deletion Protection"),
    ],
    "aws_rds_cluster": [
        ("engine",              "Engine"),
        ("engine_version",      "Version"),
        ("storage_encrypted",   "Encrypted"),
        ("deletion_protection", "Deletion Protection"),
    ],
    "aws_s3_bucket": [
        ("versioning_enabled",      "Versioning"),
        ("acl",                     "ACL"),
        ("sse_algorithm",           "Encryption"),
        ("block_public_acls",       "Block Public ACLs"),
        ("force_destroy",           "Force Destroy"),
    ],
    "aws_lb": [
        ("load_balancer_type",          "Type"),
        ("internal",                    "Internal"),
        ("enable_deletion_protection",  "Deletion Protection"),
        ("drop_invalid_header_fields",  "Drop Invalid Headers"),
    ],
    "aws_lambda_function": [
        ("runtime",     "Runtime"),
        ("memory_size", "Memory (MB)"),
        ("timeout",     "Timeout (s)"),
        ("handler",     "Handler"),
    ],
    "aws_eks_cluster": [
        ("version",                  "K8s Version"),
        ("endpoint_private_access",  "Private Endpoint"),
        ("endpoint_public_access",   "Public Endpoint"),
    ],
    "aws_vpc": [
        ("cidr_block",          "CIDR"),
        ("enable_dns_hostnames", "DNS Hostnames"),
        ("enable_dns_support",  "DNS Support"),
    ],
    "aws_security_group": [
        ("ingress_from_port",  "Ingress From"),
        ("ingress_to_port",    "Ingress To"),
        ("ingress_protocol",   "Protocol"),
        ("ingress_cidr_blocks","Ingress CIDR"),
    ],
    "aws_cloudfront_distribution": [
        ("viewer_protocol_policy",   "Viewer Protocol"),
        ("minimum_protocol_version", "Min TLS"),
    ],
    "aws_iam_role": [
        ("max_session_duration", "Max Session (s)"),
    ],
    "aws_dynamodb_table": [
        ("billing_mode",   "Billing Mode"),
        ("hash_key",       "Hash Key"),
        ("read_capacity",  "Read Capacity"),
        ("write_capacity", "Write Capacity"),
    ],
    "aws_sqs_queue": [
        ("sse_enabled",             "SSE"),
        ("visibility_timeout_seconds", "Visibility Timeout"),
        ("message_retention_seconds",  "Retention (s)"),
    ],
    "aws_kms_key": [
        ("enable_key_rotation", "Key Rotation"),
        ("deletion_window_in_days", "Deletion Window (d)"),
    ],
}


def _attr_source(attr_key: str, attr_val: str, resource: dict, user_answers: dict) -> str:
    """Determine color source for a single attribute value.

    IMAGE   – attr came from the diagram (present in resource attrs but NOT inferred)
    DEFAULT – attr was filled by YAML/security baseline (in inferred_defaults)
    USER    – value matches something the user typed in Q&A
    AUTO    – LLM generated it without diagram/template basis
    """
    val_lower = str(attr_val).strip().lower()

    # User supplied a matching value
    if user_answers:
        for ans in user_answers.values():
            if str(ans).strip().lower() == val_lower:
                return "USER"

    inferred = resource.get("inferred_defaults", {})
    if attr_key in inferred:
        return "DEFAULT"

    # If the attr came from the raw node attrs (Agent 1 ground-truth)
    # we mark it IMAGE; otherwise AUTO.
    node_attrs = resource.get("attrs", {})
    if attr_key in node_attrs:
        return "IMAGE"

    return "AUTO"


def _settings_rows_html(resource: dict, user_answers: dict) -> str:
    """Build the HTML settings rows for a resource card."""
    tf_type  = resource.get("tf_type", "")
    keys     = _SETTINGS_KEYS.get(tf_type, [])
    attrs    = resource.get("attrs", {})
    inferred = resource.get("inferred_defaults", {})
    # Merge inferred into attrs view (inferred may not be in attrs dict itself)
    all_attrs = {**attrs, **inferred}

    rows: list[str] = []
    for attr_key, label in keys:
        val = all_attrs.get(attr_key)
        if val is None or str(val).upper() in ("UNKNOWN", ""):
            continue
        source = _attr_source(attr_key, val, resource, user_answers)
        color, badge_text = _BADGE_HTML.get(source, ("#ef4444", "🟥 AUTO"))
        rows.append(
            f'      <tr>'
            f'<td class="set-key">{label}</td>'
            f'<td class="set-val">{val}</td>'
            f'<td><span class="badge" style="background:{color}">{badge_text}</span></td>'
            f'</tr>'
        )
    return "\n".join(rows)


_BADGE_HTML: dict[str, tuple[str, str]] = {
    "IMAGE":   ("#22c55e", "🟩 IMAGE"),
    "DEFAULT": ("#eab308", "🟨 DEFAULT"),
    "USER":    ("#f97316", "🟧 USER"),
    "AUTO":    ("#ef4444", "🟥 AUTO"),
}

_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Terraform Architecture Report</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<style>
  :root {{
    --bg: #0a1628; --surface: #111f38; --surface2: #162440;
    --border: #1e3a5f; --border2: #243d5c;
    --green: #4ade80; --green-dim: #22c55e; --green-glow: rgba(74,222,128,.12);
    --accent: #34d399;
    --muted: #64b896; --muted2: #4a9a7a;
    --font: 'Inter', system-ui, sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--green); font-family: var(--font);
          padding: 2.5rem; line-height: 1.65;
          background-image: radial-gradient(ellipse at 20% 10%, rgba(52,211,153,.06) 0%, transparent 60%),
                            radial-gradient(ellipse at 80% 90%, rgba(74,222,128,.04) 0%, transparent 60%); }}
  h1 {{ font-size: 1.85rem; font-weight: 700;
        background: linear-gradient(90deg, #4ade80, #34d399, #22c55e);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        background-clip: text;
        border-bottom: 1px solid var(--border); padding-bottom: .6rem; margin-bottom: 1.5rem; }}
  .subtitle {{ font-size: .8rem; color: var(--muted2); margin-top: -.8rem; margin-bottom: 1.5rem; }}
  .legend {{ background: var(--surface); border: 1px solid var(--border);
             border-radius: .5rem; padding: .75rem 1.25rem; margin-bottom: 2.5rem;
             font-size: .82rem; color: var(--muted); display: flex; flex-wrap: wrap;
             align-items: center; gap: .5rem; }}
  .legend-title {{ font-weight: 600; color: var(--green-dim); margin-right: .25rem; }}
  .group {{ margin-bottom: 2.5rem; }}
  .group-header {{ font-size: 1.1rem; font-weight: 700; color: var(--accent);
                   border-left: 3px solid var(--accent); padding-left: .75rem;
                   margin-bottom: .75rem; letter-spacing: .02em; }}
  /* Resource card: stack vertically (name row + settings) */
  .resource-card {{ background: var(--surface); border: 1px solid var(--border);
                    border-radius: .6rem; margin-bottom: .6rem;
                    overflow: hidden; transition: border-color .2s; }}
  .resource-card:hover {{ border-color: var(--green-dim); box-shadow: 0 0 0 1px var(--green-dim),
                           inset 0 0 20px var(--green-glow); }}
  /* Name row */
  .card-name-row {{ display: flex; align-items: center; gap: .75rem;
                    padding: .7rem 1rem; cursor: pointer;
                    user-select: none; }}
  .index-label {{ font-family: monospace; font-size: .85rem; color: var(--muted2);
                  min-width: 7rem; font-weight: 700; letter-spacing: .04em; }}
  .name-label  {{ color: var(--muted); font-size: .8rem; margin-right: .2rem; }}
  .name-value  {{ font-family: monospace; font-size: .95rem; color: var(--green);
                  font-weight: 700; }}
  .chevron {{ margin-left: auto; color: var(--muted2); font-size: .7rem;
              transition: transform .2s; }}
  .card-name-row.open .chevron {{ transform: rotate(180deg); }}
  /* Settings panel */
  .card-settings {{ display: none; border-top: 1px solid var(--border2);
                    background: var(--surface2); padding: .5rem 1rem .75rem 1rem; }}
  .card-settings.open {{ display: block; }}
  .settings-title {{ font-size: .7rem; font-weight: 700; letter-spacing: .08em;
                     color: var(--muted2); text-transform: uppercase;
                     padding: .35rem 0 .4rem; }}
  table.settings-table {{ width: 100%; border-collapse: collapse; font-size: .82rem; }}
  .set-key {{ color: var(--muted); padding: .2rem .5rem .2rem 0; width: 40%;
              vertical-align: middle; }}
  .set-val {{ font-family: monospace; color: var(--green); font-weight: 600;
              padding: .2rem .5rem; vertical-align: middle; }}
  .set-badge {{ vertical-align: middle; padding: .2rem 0; }}
  .no-settings {{ color: var(--muted2); font-size: .78rem; padding: .25rem 0; font-style: italic; }}
  /* Badges */
  .badge {{ display: inline-block; border-radius: 9999px; padding: .12rem .55rem;
            font-size: .72rem; font-weight: 700; color: #0a1628;
            margin-left: .35rem; white-space: nowrap; }}
</style>
</head>
<body>
<h1>Terraform Architecture Report</h1>
<p class="subtitle">Generated by TFGen &mdash; Resource Indexing + Name &amp; Settings Coloring</p>
<div class="legend">
  <span class="legend-title">Color key:</span>
  <span class="badge" style="background:#22c55e">🟩 IMAGE</span><span> from diagram</span>
  <span style="color:var(--border2)">|</span>
  <span class="badge" style="background:#eab308">🟨 DEFAULT</span><span> system/YAML</span>
  <span style="color:var(--border2)">|</span>
  <span class="badge" style="background:#f97316">🟧 USER</span><span> user input</span>
  <span style="color:var(--border2)">|</span>
  <span class="badge" style="background:#ef4444">🟥 AUTO</span><span> LLM-invented</span>
</div>
{groups}
<script>
  document.querySelectorAll('.card-name-row').forEach(row => {{
    row.addEventListener('click', () => {{
      row.classList.toggle('open');
      row.nextElementSibling.classList.toggle('open');
    }});
  }});
</script>
</body>
</html>
"""

_GROUP_TEMPLATE = """\
<div class="group">
  <div class="group-header">{heading} ({count})</div>
  {cards}
</div>"""

_CARD_TEMPLATE = """\
  <div class="resource-card">
    <div class="card-name-row">
      <span class="index-label">{index}</span>
      <span>
        <span class="name-label">Name:</span>
        <span class="name-value">{name}</span>
        <span class="badge" style="background:{color}">{badge_text}</span>
      </span>
      <span class="chevron">&#9660;</span>
    </div>
    <div class="card-settings">
      <div class="settings-title">&#9881; Settings</div>
      {settings_content}
    </div>
  </div>"""


def build_html_report(ir: dict, answers: dict | None = None) -> str:
    """Build the same report as an HTML document (dark-mode, green-font, PDF-ready).

    Each resource card now includes a collapsible Settings panel listing
    key attributes (instance type, runtime, engine, etc.) with their own
    IMAGE / DEFAULT / USER / AUTO color badges.
    """
    resources: list[dict] = ir.get("resources", [])
    user_answers: dict = answers or {}

    groups: dict[str, list[dict]] = {}
    for r in resources:
        tf = r.get("tf_type", "unknown")
        groups.setdefault(tf, []).append(r)

    group_blocks: list[str] = []
    for tf_type, group in groups.items():
        prefix  = _prefix(tf_type)
        heading = _heading(tf_type)
        cards: list[str] = []
        for i, r in enumerate(group, start=1):
            index_label = f"{prefix}-{i:02d}"
            name        = r.get("name") or r.get("label") or r.get("id") or "unnamed"
            source      = _resolve_name_source(r, name, user_answers)
            color, badge_text = _BADGE_HTML.get(source.upper(), ("#ef4444", "🟥 AUTO"))

            # ── Settings panel ────────────────────────────────────────────────
            setting_rows = _settings_rows_html(r, user_answers)
            if setting_rows:
                settings_content = (
                    '<table class="settings-table">\n'
                    f'{setting_rows}\n'
                    '</table>'
                )
            else:
                settings_content = '<p class="no-settings">No key settings tracked for this resource type.</p>'

            cards.append(_CARD_TEMPLATE.format(
                index=index_label, name=name, color=color, badge_text=badge_text,
                settings_content=settings_content,
            ))
        group_blocks.append(_GROUP_TEMPLATE.format(
            heading=heading, count=len(group), cards="\n".join(cards),
        ))

    return _HTML_TEMPLATE.format(groups="\n".join(group_blocks))


# ── Write report to disk ──────────────────────────────────────────────────────

def write_reports(ir: dict, answers: dict | None, out_dir: str | Path) -> tuple[Path, Path]:
    """Write RESOURCE_REPORT.md and RESOURCE_REPORT.html to out_dir/files/.

    Returns the (md_path, html_path) tuple.
    """
    base = Path(out_dir) / "files"
    base.mkdir(parents=True, exist_ok=True)

    md_path   = base / "RESOURCE_REPORT.md"
    html_path = base / "RESOURCE_REPORT.html"

    md_path.write_text(build_report(ir, answers),       encoding="utf-8")
    html_path.write_text(build_html_report(ir, answers), encoding="utf-8")

    return md_path, html_path
