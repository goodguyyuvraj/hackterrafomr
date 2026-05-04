"""Templates for Agent 2 — Enrichment (S2a: node→resource mapping / S2b: Q&A merge)

AWS is the only supported provider.
Questions are generated once per pipeline run — no re-asking.
"""

# ── S2a: Enrichment ───────────────────────────────────────────────────────────

ENRICHMENT_SYSTEM_PROMPT = (
    "You are a senior AWS Terraform architect. Return STRICT JSON only."
)

ENRICHMENT_PROMPT = """\
Map every diagram node to its AWS Terraform resource type.
Provider: aws
Nodes: {nodes_json}

RULES:
1. One resource per node, same order. Never merge/drop/invent.
2. Copy type_hint and connects_to exactly from each node.
3. Resolve tf_type using this table:
{type_table}
   If type_hint is not listed, infer the closest real AWS Terraform resource type.
4. Merge node.attrs into resource.attrs first, then set any remaining attrs readable
   from the diagram label. Mark anything genuinely unknown as "UNKNOWN".
5. Pre-enforce security defaults: {sec_presets}

Return: {{"resources":[{{"id":"<snake_case>","label":"<orig>","provider":"aws","type_hint":"<>","tf_type":"<>","connects_to":[],"attrs":{{}},"depends_on":[]}}]}}\
"""

# ── S2b: Q&A merge ────────────────────────────────────────────────────────────

QA_MERGE_SYSTEM_PROMPT = (
    "You are a Terraform resource editor. Return STRICT JSON only."
)

QA_MERGE_PROMPT = """\
Merge answers into resources. No UNKNOWN may survive.

Resources: {resources_json}
Answers:   {answers_json}
Still unresolved: {missing}

RULES:
1. Match answer → resource by label, set attr. Non-empty overwrites; blank keeps existing. Never write UNKNOWN.
2. env=prod → multi_az=true where applicable.
3. GLOBAL answers apply to all resources.
4. Preserve type_hint, connects_to. Never change id, tf_type, provider.
5. Infer depends_on from connects_to: if A connects_to B, A depends_on B's id.
6. Re-enforce security overrides:
{locked}
7. Remove any remaining UNKNOWN attrs after merge.

Return: {{"resources":[{{"id":"<>","label":"<>","provider":"aws","type_hint":"<>","tf_type":"<>","attrs":{{}},"connects_to":[],"depends_on":[]}}]}}\
"""

# ── Question generation ───────────────────────────────────────────────────────

QUESTION_GEN_SYSTEM_PROMPT = (
    "You are a senior AWS Terraform architect. Return STRICT JSON only."
)

QUESTION_GEN_PROMPT = """\
You are generating the Q&A step before Terraform code is produced.
Ask EXACTLY 8–10 questions. After answers, `terraform validate` must pass.
All infrastructure is AWS.

RESOURCES:
{context_json}

QUESTION TAXONOMY — every question belongs to one pillar:
  [TYPE]        What the resource IS: size/tier, AMI, DB engine+version, runtime, storage class.
                GOOD: "[instance_type] What size for 'app-server'? (t3.medium=2vCPU/4GB, t3.large=2vCPU/8GB)"
  [ACCESS]      Who/what can reach it: subnet placement, SG port rules, internet-facing flag, CIDR.
                GOOD: "[publicly_accessible] 'rds-mysql-db' connects to 'app-server' — DB endpoint internet-reachable or private-only?"
  [PERMISSIONS] What it can DO: IAM role ARN, execution role, instance profile.
                GOOD: "[role] 'lambda-processor' calls 'rds-mysql-db' and S3 — what execution role ARN?"

RULES:
1. Use exact resource label + connects_to in question. Format: "[tf_attr] question with examples."
2. Consolidate: one region question for all resources.
3. Priority: TYPE → ACCESS → PERMISSIONS. Cover must_resolve first, pad to min 8.
4. Never ask about: known_attrs (already resolved), security-locked attrs ({locked}), resource names.

Return JSON 8–10 items:
{{"questions":[{{"resource_label":"<label or GLOBAL>","attr":"<tf attr>","pillar":"TYPE|ACCESS|PERMISSIONS","question":"[attr] ..."}}]}}\
"""