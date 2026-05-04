# TFGen — Project Overview

## What It Is

**TFGen** is an **AWS-only, single-pass, multi-agent pipeline** that converts an architecture diagram image (PNG/JPG) into a fully deployable **9-file Terraform project**.

It uses **Azure OpenAI GPT-4o** (vision) as the LLM backend and **LangGraph** as the agent orchestration framework. It runs as either a **CLI tool** or a **FastAPI REST server**.

---

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | Azure OpenAI GPT-4o (vision) |
| Agent orchestration | LangGraph (`StateGraph` + `MemorySaver`) |
| Async web server | FastAPI + Uvicorn |
| Config / State | Python `TypedDict` (`state.py`) |
| Question templates | YAML (`resources/<type>/questions.yaml`) |
| Python environment | **venv** (required) |

**Dependencies** (`requirements.txt`):
- `langgraph>=0.2.0` — graph-based agent runner
- `langchain>=0.3.0` + `langchain-openai>=0.1.0` — LLM client
- `langchain-mcp-adapters>=0.2.0` + `mcp>=1.0.0` — MCP tooling (disabled by default)
- `fastapi` + `uvicorn` + `python-multipart` — API server
- `pyyaml>=6.0` — YAML template loading

---

## Project Layout

```
tfgen/
├── config.py              ← Azure OpenAI creds + all pipeline settings
├── state.py               ← Shared State TypedDict + LLM call helpers (ask / ask_json)
├── graph.py               ← LangGraph pipeline wiring (single-pass, 7 nodes)
├── main.py                ← FastAPI server + CLI entry point
├── agent_trace.py         ← Per-agent I/O trace recorder
├── guardrails.py          ← Python-deterministic sanity checks (no LLM)
├── resource_loader.py     ← Loads YAML questions & defaults per resource type
├── requirements.txt
│
├── agents/                ← One file per pipeline stage
│   ├── agent1_extraction.py      (S1 — diagram → nodes)
│   ├── agent2_enrichment.py      (S2 — nodes → TF resources + Q&A)
│   ├── agent3_normalizer.py      (S3 — resources → normalized IR)
│   ├── agent4_generator.py       (S4 — IR → 9 HCL files)
│   ├── agent5_validator.py       (S5 — validate A·B·C·D layers)
│   └── orchestration_agent.py    (S6 — bundle + escalation report)
│
├── templates/             ← LLM prompt strings (separate from agent logic)
│   ├── agent1_templates.py
│   ├── agent2_templates.py
│   ├── agent3_templates.py
│   ├── agent4_templates.py
│   └── agent5_templates.py
│
├── resources/             ← Per-resource YAML config (10 AWS resource types)
│   ├── ec2/ s3/ rds/ vpc/ alb/ lambda/ eks/ security_group/ cloudfront/ iam_role/
│   │   ├── questions.yaml   ← what to ask the user
│   │   └── defaults.yaml    ← values to use when user skips
│
├── input_images/          ← Drop diagram images here
├── output/                ← All generated files land here
│   ├── files/             ← 9 Terraform files (or ESCALATION.md on FAIL)
│   ├── trace/             ← Per-agent input.txt / output.txt / error.txt
│   └── terraform_bundle.zip
└── venv/                  ← Python virtual environment (must be activated)
```

---

## Pipeline Flow (Single-Pass, No Retry Loops)

```
User uploads diagram image
    │
    ▼
Agent 1 — Extraction (S1)
  • GPT-4o vision reads the image
  • Extracts every infrastructure node (label, type_hint, connects_to, attrs)
  • Guardrail: confidence < 0.85 → reject; deduplicates labels
    │
    ▼
Agent 2 — Enrichment (S2)
  • Maps type_hint → canonical tf_type  (e.g. EC2 → aws_instance)
  • Applies security overrides (S3 ACL, public-access-block, SSE)
  • Strips diagram-only annotations (role, replication, distribution...)
  • Identifies missing required attributes per resource type
    │
    ▼
S2b — Q&A (human-in-the-loop, ask ONCE)
  • Questions sourced from YAML templates → LLM supplement → hardcoded fallbacks
  • Blank Enter = use YAML defaults. No re-asking.
  • API mode: POST /answer/<thread_id>
    │
    ▼
Agent 3 — Normalizer (S3)
  • Builds the Intermediate Representation (IR)
  • Varifies secrets → replaces plaintext values with var.* references
  • Enforces security attribute baselines (encryption, deletion protection, IMDSv2...)
  • Attaches security flags for agent5 to evaluate
    │
    ▼
Agent 4 — Generator (S4)
  • One LLM call per resource block → assembles main.tf
  • One LLM call per auxiliary file (8 more files)
  • Appends hardcoded literal security attrs (force_destroy=false, acl="private"...)
  • Guardrail: checks all 9 required files exist and are non-empty
    │
    ▼
Agent 5 — Validator (S5)
  • Layer A: HCL syntax check
  • Layer B: Security controls (encryption, public-access, IMDSv2, S3 ACL...)
  • Layer C: IR drift (resource count mismatch vs IR)
  • Layer D: Deployability hints
  • False-positive demotion: known LLM hallucinations demoted from error → warn
  • Decision is DETERMINISTIC (Python), not LLM-chosen:
      - Any error finding → FAIL
      - Only warn findings → WARN
      - No findings       → PASS
    │
    ├── PASS / WARN ──▶ Orchestration Agent (S6)
    │                      • Writes all 9 files to output/files/
    │                      • Zips into terraform_bundle.zip
    │                      • Returns bundle_path
    │
    └── FAIL ──────────▶ write_escalation_report()
                           • Writes ESCALATION.md with findings
                           • Writes partial HCL files for human review
                           • Pipeline stops — no automatic retry
```

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| **AWS-only** | Multi-cloud branching removed — simplifies all agent prompts |
| **Single-pass, no retry loops** | Retry loops caused infinite cycling due to LLM inconsistency across runs |
| **WARN is non-blocking** | WARN findings deliver the bundle; only FAIL stops the pipeline |
| **Deterministic decision** | LLM-returned decision is ignored; Python derives it from findings |
| **False-positive demotion** | Python regex patterns demote known LLM hallucinations before deciding |
| **YAML question templates** | Questions and defaults editable without any code changes |
| **Per-agent I/O tracing** | Every agent writes input.txt + output.txt for easy debugging |
| **Secret varification** | Sensitive attrs (password, token, key...) → var.* references, never plaintext |
| **Diagram annotation stripping** | Labels like `role: primary` are removed — not valid HCL args |

---

## State Object (shared across all agents)

```python
class State(TypedDict):
    image_b64:   str         # base64 input image
    image_mime:  str         # e.g. "image/png"
    providers:   list[str]   # always ["aws"]
    nodes:       list[dict]  # Agent 1 output — raw extracted nodes
    confidence:  float       # Agent 1 confidence score
    resources:   list[dict]  # Agent 2 output — enriched TF resources
    questions:   list[str]   # S2b — clarification questions
    answers:     dict        # S2b — user answers
    ir:          dict        # Agent 3 output — normalized IR
    files:       dict        # Agent 4 output — 9 TF files keyed by filename
    findings:    list[dict]  # Agent 5 output — validation findings
    decision:    str         # PASS | WARN | FAIL
    retries:     int         # incremented each generation pass
    bundle_path: str         # path to terraform_bundle.zip
    error:       str         # pipeline error message
```

---

## Configuration (`config.py`)

| Setting | Default | Notes |
|---|---|---|
| `AZURE_OPENAI_API_KEY` | (hardcoded) | Override via env var |
| `AZURE_OPENAI_ENDPOINT` | (hardcoded) | Override via env var |
| `AZURE_OPENAI_DEPLOYMENT` | `gpt-4o` | |
| `CONFIDENCE_THRESHOLD` | `0.85` | Reject diagram if confidence below this |
| `MAX_QA_QUESTIONS` | `10` | Questions asked in one batch |
| `MIN_NODES` / `MAX_NODES` | `1` / `100` | Guardrail bounds |
| `MAX_UNKNOWN_RATIO` | `0.5` | Fail if >50% attrs unresolved |
| `REQUIRED_TF_FILES` | (9 files) | Checked after generation |
| `SERVER_HOST` / `SERVER_PORT` | `0.0.0.0` / `8000` | FastAPI server |

---

## Running the Project (in venv)

```powershell
# Activate the virtual environment (Windows)
cd C:\Users\Yuvraj\Desktop\tfgen
.\venv\Scripts\activate

# CLI mode
python main.py input_images\diagram.png
python main.py input_images\diagram.png --skip-qa   # skip all Q&A, use defaults

# API server mode (then open http://localhost:8000/docs)
python main.py
```

### API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/run` | Upload diagram image, start pipeline |
| POST | `/answer/<thread_id>` | Submit Q&A answers |
| GET | `/status/<thread_id>` | Poll pipeline status |
| GET | `/download/<thread_id>` | Download `terraform_bundle.zip` |

---

## Output Files Generated

| File | Description |
|---|---|
| `main.tf` | All resource blocks |
| `variables.tf` | Input variable declarations |
| `outputs.tf` | Output values (IDs, ARNs, endpoints) |
| `locals.tf` | Tags, naming prefix, environment |
| `providers.tf` | AWS provider + terraform version constraint |
| `data.tf` | Data sources |
| `backend.tf` | S3 remote state backend |
| `terraform.tfvars` | Non-sensitive example values |
| `README.md` | Resource list + usage instructions |
| `ESCALATION.md` | Written only on FAIL — human review report |

---

## Supported AWS Resource Types

| type_hint | tf_type |
|---|---|
| EC2 | `aws_instance` |
| RDS | `aws_db_instance` |
| S3 | `aws_s3_bucket` |
| ALB / ELB | `aws_lb` |
| Lambda | `aws_lambda_function` |
| EKS | `aws_eks_cluster` |
| VPC | `aws_vpc` |
| SecurityGroup | `aws_security_group` |
| CloudFront | `aws_cloudfront_distribution` |
| IAMRole | `aws_iam_role` |
