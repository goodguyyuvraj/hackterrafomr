"""Templates for Agent 1 — Extraction (S1: diagram analysis + node extraction)

AWS is the only supported provider.  All extracted nodes are treated as AWS.
"""

SYSTEM_PROMPT = (
    "You are a strict AWS infrastructure diagram analyser. Return JSON only."
)

EXTRACTION_PROMPT = """\
Analyse this AWS architecture diagram and extract ALL infrastructure components.

{hint_line}

EXTRACTION RULES:

1. NODE IDENTIFICATION
   - Extract every visible component as a node. Never skip. Never return empty list.
   - Include networking components (VPC, Subnet, Security Group, IGW, NAT).

2. LABEL (CRITICAL)
   - Use the exact text label visible on or below the component icon.
   - If no text: infer from type: ec2-app-server / rds-mysql-db / eks-cluster-1
   - Labels must be unique, lowercase-hyphenated, human-readable. Never "?" or "unknown".

3. TYPE_HINT (CRITICAL) — pick the single closest AWS match:
   EC2, S3, RDS, VPC, ALB, ELB, Lambda, EKS, SecurityGroup, IGW, NAT,
   Route53, CloudFront, SNS, SQS, DynamoDB, ElastiCache, Redshift
   Never empty. Never "unknown".

4. CONNECTIONS — read every arrow, line, and flow indicator:
   - connects_to lists labels of nodes this component sends traffic TO or depends ON.
   - Read arrow direction: A → B means A connects_to B, not the reverse.
   - If bidirectional or unclear, list both directions.
   - Never use "?". No match → empty list [].

5. ATTRS — harvest every value visible in the diagram (reduces questions later):
   - CIDR blocks, port numbers, engine names, instance sizes, runtime labels,
     storage sizes, environment tags, AZ labels.
   - Connection labels: "port 3306", "HTTPS 443", "TCP 5432" → set as port/protocol attrs.
   - Use "UNKNOWN" ONLY when the value is genuinely not visible anywhere.

Return:
{{
  "confidence": <0.0-1.0>,
  "nodes": [
    {{
      "label":       "<unique-hyphenated-label>",
      "provider":    "aws",
      "type_hint":   "<valid_type_hint>",
      "connects_to": ["<label_of_connected_node>"],
      "attrs":       {{"<attr>": "<value or UNKNOWN>"}}
    }}
  ]
}}

Confidence threshold: {confidence_threshold} — score below this means the diagram is unclear.
Do not invent nodes not visible in the diagram.\
"""
