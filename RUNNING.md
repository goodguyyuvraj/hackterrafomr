# TerraformCodeGenerator — Running Instructions

## Project structure

```
tfgen/
├── config.py                      ← all settings (AWS only)
├── state.py                       ← shared State TypedDict + LLM helpers
├── graph.py                       ← LangGraph pipeline wiring (single-pass)
├── main.py                        ← FastAPI server + CLI entry point
├── agent_trace.py                 ← per-agent I/O recording utility
├── resource_loader.py             ← loads YAML question templates & defaults
├── requirements.txt
├── agents/
│   ├── agent1_extraction.py       ← S1  GPT-4o vision — extract AWS nodes
│   ├── agent2_enrichment.py       ← S2  enrich + S2b Q&A merge
│   ├── agent3_normalizer.py       ← S3  IR normalization + secret varification
│   ├── agent4_generator.py        ← S4  generate 9 TF files (one call/resource)
│   ├── agent5_validator.py        ← S5  layers A·B·C·D
│   └── orchestration_agent.py     ← S6  bundle + escalation report
├── resources/                     ← 10 AWS resource folders
│   ├── s3/                        ← aws_s3_bucket
│   │   ├── questions.yaml         ← questions to ask the user
│   │   └── defaults.yaml         ← defaults used when user skips questions
│   ├── ec2/                       ← aws_instance
│   ├── rds/                       ← aws_db_instance
│   ├── vpc/                       ← aws_vpc
│   ├── alb/                       ← aws_lb
│   ├── lambda/                    ← aws_lambda_function
│   ├── eks/                       ← aws_eks_cluster
│   ├── security_group/            ← aws_security_group
│   ├── cloudfront/                ← aws_cloudfront_distribution
│   └── iam_role/                  ← aws_iam_role
└── output/                        ← generated files appear here
    └── <image_name>/              ← one folder per run (named after the diagram)
        ├── files/                 ← 9 Terraform files
        ├── trace/                 ← per-agent I/O trace files
        │   ├── agent1_extraction/
        │   │   ├── input.txt
        │   │   └── output.txt
        │   ├── agent2_enrichment/
        │   ├── agent2_qa_merge/
        │   ├── agent3_normalizer/
        │   ├── agent4_generator/
        │   ├── agent5_validator/
        │   └── orchestration_agent/
        └── terraform_bundle.zip
```

## Pipeline flow (single-pass — no retry loops)

```
User uploads AWS diagram
  └─▶ Agent 1 (S1)   — extract AWS nodes   [conf < 0.85 → reject]
        └─▶ Agent 2 (S2)   — enrich → TF resource types
              └─▶ S2b      — human Q&A (ask once, blank = use defaults)
                    └─▶ Agent 3 (S3) — IR normalization + secret varification
                          └─▶ Agent 4 (S4) — generate 9 HCL files
                                └─▶ Agent 5 (S5) — validate A·B·C·D
                                      ├─ PASS → Orchestration Agent (S6) → bundle
                                      ├─ WARN → Orchestration Agent (S6) → bundle
                                      └─ FAIL → ESCALATION.md  (stop, no retry)
```

**Key design decisions:**
- **AWS only** — no multi-cloud branching in this version
- **Single-pass** — no retry loops. WARN is non-blocking. FAIL writes escalation and stops.
- **Ask once** — questions are asked in one batch. Blank Enter = use YAML defaults.
- **Per-agent tracing** — every agent writes `input.txt` / `output.txt` to `output/trace/`

---

## 1. Install

```bash
cd tfgen
pip install -r requirements.txt
```

---

## 2. Configure

Edit `config.py` and confirm your Azure OpenAI credentials:

```python
AZURE_OPENAI_API_KEY    = "..."
AZURE_OPENAI_ENDPOINT   = "..."
AZURE_OPENAI_DEPLOYMENT = "gpt-4o"
AZURE_OPENAI_API_VER    = "2024-12-01-preview"
```

Or set as environment variables (takes priority):

```bash
export AZURE_OPENAI_API_KEY=...
export AZURE_OPENAI_ENDPOINT=...
```

Other settings in `config.py`:

| Setting | Default | Description |
|---|---|---|
| `CONFIDENCE_THRESHOLD` | `0.85` | Min diagram confidence to proceed |
| `MAX_QA_QUESTIONS` | `10` | Max Q&A questions asked once |
| `OUTPUT_DIR` | `./output` | Where files, zip, and trace are saved |
| `SERVER_PORT` | `8000` | FastAPI port |

---

## 3. Run — CLI

```bash
# Standard run
python main.py diagram.png

# Skip Q&A step (all defaults applied automatically)
python main.py diagram.png --skip-qa
```

The CLI will:
1. Extract AWS nodes from the diagram (Agent 1)
2. Pause for Q&A if clarifications are needed (S2b)
   - Press **Enter** on any question to skip it — the YAML default is used
   - All questions are shown **once only**
3. Normalize → Generate → Validate → Bundle (single-pass)
4. Print result: PASS / WARN (both deliver the bundle) or FAIL (escalation report)

---

## 4. Run — FastAPI server

```bash
python main.py
# Swagger UI → http://localhost:8000/docs
```

### API flow

```bash
# Step 1 — upload AWS diagram
curl -X POST http://localhost:8000/run \
  -F "image=@diagram.png"
# → { "thread_id": "...", "providers": ["aws"], "status": "awaiting_qa", "questions": [...] }

# Step 2 — if status=awaiting_qa, submit answers (omit any key to use defaults)
curl -X POST http://localhost:8000/answer/<thread_id> \
  -H "Content-Type: application/json" \
  -d '{"answers": {"What instance type?": "t3.medium"}}'

# Step 3 — poll until complete
curl http://localhost:8000/status/<thread_id>
# → { "status": "complete", "decision": "PASS|WARN", "findings": [...] }

# Step 4 — download bundle
curl -O http://localhost:8000/download/<thread_id>
# → terraform_bundle.zip
```

---

## 5. Output

On success (`PASS` or `WARN`), `output/` contains one folder per run:

```
output/
└── <image_name>/               ← named after the diagram (CLI) or thread_id (API)
    ├── terraform_bundle.zip    ← download this
    ├── files/
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── outputs.tf
    │   ├── locals.tf
    │   ├── providers.tf
    │   ├── data.tf
    │   ├── backend.tf
    │   ├── terraform.tfvars
    │   └── README.md
    └── trace/
        ├── agent1_extraction/
        │   ├── input.txt       ← what the agent received
        │   └── output.txt      ← what it returned
        ├── agent2_enrichment/
        │   ├── input.txt
        │   └── output.txt
        ├── agent2_qa_merge/
        ├── agent3_normalizer/
        ├── agent4_generator/
        ├── agent5_validator/
        └── orchestration_agent/
            ├── input.txt
            └── output.txt
```

Running the pipeline twice with `diagram_a.png` and `diagram_b.png` produces:
```
output/
├── diagram_a/
│   ├── files/  ├── trace/  └── terraform_bundle.zip
└── diagram_b/
    ├── files/  ├── trace/  └── terraform_bundle.zip
```

---

## 6. Resource question templates

Questions are driven by `resources/<type>/questions.yaml`.
Defaults (used when user skips) come from `resources/<type>/defaults.yaml`.

To change what is asked for a resource, edit the YAML file directly — no code change needed.

Example — to change the default EC2 instance type:
```yaml
# resources/ec2/defaults.yaml
defaults:
  instance_type: "t3.medium"   ← change this
```

---

## 7. Deploy with Terraform (after generation)

```bash
cd output/files
terraform init
terraform plan
terraform apply
```
