"""TerraformCodeGenerator — entry point.

Supports two modes:
  CLI  : python main.py <image_path> [--skip-qa]
  API  : python main.py  (starts FastAPI on SERVER_HOST:SERVER_PORT)

Pipeline is single-pass (no retry loops).
AWS is the only supported provider.
Questions are asked once; blank answers use YAML defaults.
"""
import asyncio, base64, mimetypes, sys, uuid
from pathlib import Path
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from graph import graph
from state import State
import agent_trace
import config

app = FastAPI(title="TerraformCodeGenerator")
_threads: dict[str, bool] = {}

def _cfg(tid):        return {"configurable": {"thread_id": tid}}
def _snap(tid):       return graph.get_state(_cfg(tid))
def _waiting_qa(tid): return "agent2_qa_merge" in (_snap(tid).next or [])
def _st(tid):         return _snap(tid).values

def _run_dir(name: str) -> str:
    """Return a run-scoped output directory path: output/<name>/

    'name' is the image filename stem (CLI) or the thread_id (API).
    The folder is created lazily by the agents — we just compute the path here.
    """
    import re
    safe = re.sub(r"[^\w\-]", "_", name)[:64].strip("_") or "run"
    return str(Path(config.OUTPUT_DIR) / safe)

def _blank(b64: str, mime: str, run_dir: str = "") -> State:
    return {
        "image_b64":   b64,
        "image_mime":  mime,
        "providers":   ["aws"],
        "run_dir":     run_dir,
        "nodes":       [],
        "confidence":  0.0,
        "resources":   [],
        "questions":   [],
        "answers":     {},
        "ir":          {},
        "files":       {},
        "findings":    [],
        "decision":    "",
        "retries":     0,
        "bundle_path": "",
        "error":       "",
    }

# Node labels shown to user during streaming
NODE_LABELS = {
    "agent1_extraction":   "[Agent 1 / S1]   Analysing diagram and extracting nodes...",
    "agent2_enrichment":   "[Agent 2 / S2]   Mapping nodes to Terraform resource types...",
    "agent2_qa_merge":     "[Agent 2 / S2b]  Merging your answers into resources...",
    "agent3_normalizer":   "[Agent 3 / S3]   Normalizing IR — inferring defaults, hashing secrets...",
    "agent4_generator":    "[Agent 4 / S4]   Generating Terraform files (9 files, one per call)...",
    "agent5_validator":    "[Agent 5 / S5]   Validating — Syntax / Security / IR Drift / Deployability...",
    "agent6_improver":     "[Agent 6 / S6]   Improving — fixing findings, applying least-privilege defaults...",
    "orchestration_agent": "[Orchestration / S7] Bundling output files...",
}

async def _stream_graph(input_or_none, cfg: dict) -> None:
    """Stream graph execution printing a status line per node."""
    async for event in graph.astream(input_or_none, cfg, stream_mode="updates"):
        for node_name in event:
            label = NODE_LABELS.get(node_name)
            if label:
                print(f"  {label}")

# -- API -----------------------------------------------------------------------

@app.post("/run")
async def run(image: UploadFile = File(...)):
    raw  = await image.read()
    b64  = base64.standard_b64encode(raw).decode()
    tid  = str(uuid.uuid4())
    # Each API run gets its own folder named after the thread-id
    rd   = _run_dir(tid)
    agent_trace.set_run_dir(rd)
    await graph.ainvoke(_blank(b64, image.content_type or "image/png", rd), _cfg(tid))
    _threads[tid] = True
    st = _st(tid)
    return {
        "thread_id": tid,
        "providers": ["aws"],
        "status":    "awaiting_qa" if _waiting_qa(tid) else "running",
        "questions": st.get("questions", []),
        "error":     st.get("error", ""),
    }

@app.post("/answer/{tid}")
async def answer(tid: str, body: dict):
    if tid not in _threads:  raise HTTPException(404, "Thread not found")
    if not _waiting_qa(tid): raise HTTPException(409, "Pipeline not waiting for answers")
    graph.update_state(_cfg(tid), {"answers": body.get("answers", {})}, as_node="agent2_qa_merge")
    await graph.ainvoke(None, _cfg(tid))
    st = _st(tid)
    return {
        "status":      "complete" if st.get("bundle_path") else "running",
        "decision":    st.get("decision"),
        "bundle_path": st.get("bundle_path"),
    }

@app.get("/status/{tid}")
async def status(tid: str):
    if tid not in _threads: raise HTTPException(404, "Thread not found")
    st = _st(tid)
    return {
        "status":    "awaiting_qa" if _waiting_qa(tid) else ("complete" if st.get("bundle_path") else "running"),
        "providers": ["aws"],
        "decision":  st.get("decision"),
        "findings":  st.get("findings"),
        "error":     st.get("error"),
    }

@app.get("/download/{tid}")
async def download(tid: str):
    if tid not in _threads: raise HTTPException(404, "Thread not found")
    p = _st(tid).get("bundle_path", "")
    if not p or not Path(p).exists(): raise HTTPException(404, "Bundle not ready")
    return FileResponse(p, media_type="application/zip", filename="terraform_bundle.zip")

# -- CLI -----------------------------------------------------------------------

async def _cli():
    import argparse
    p = argparse.ArgumentParser(description="TerraformCodeGenerator CLI")
    p.add_argument("image")
    p.add_argument("--skip-qa", action="store_true",
                   help="Skip Q&A and apply YAML defaults for all questions")
    args = p.parse_args()

    img = Path(args.image)
    if not img.exists():
        print(f"[ERROR] File not found: {img}")
        sys.exit(1)

    b64  = base64.standard_b64encode(img.read_bytes()).decode()
    mime, _ = mimetypes.guess_type(str(img))
    tid  = str(uuid.uuid4())

    # Derive a run-scoped output folder from the image filename stem
    # e.g.  input_images/my_diagram.png  →  output/my_diagram/
    rd = _run_dir(img.stem)
    agent_trace.set_run_dir(rd)
    print(f"  Output dir: {rd}")

    print()
    print("=" * 60)
    print("  TerraformCodeGenerator  [AWS]")
    print("=" * 60)

    # S0-S2: extraction → enrichment (runs until Q&A interrupt)
    await _stream_graph(_blank(b64, mime or "image/png", rd), _cfg(tid))

    st = _st(tid)
    if st.get("error"):
        print(f"\n[ERROR] {st['error']}")
        sys.exit(1)

    print(f"\n  Nodes extracted : {len(st.get('nodes', []))}")
    print(f"  Confidence      : {st.get('confidence', 0):.0%}")
    print(f"  Provider        : AWS")

    # S2b: Q&A — ask all questions at once, accept blank = use defaults
    waiting = "agent2_qa_merge" in (graph.get_state(_cfg(tid)).next or [])

    if waiting and not args.skip_qa:
        qs = st.get("questions", [])
        print()
        print("-" * 60)
        print(f"  Clarification needed ({len(qs)} question(s))")
        print("  Press Enter to accept the default shown in brackets.")
        print("  All questions are asked once — no re-asking.")
        print("-" * 60)
        ans = {}
        for i, q in enumerate(qs, 1):
            try:
                response = input(f"\n  [{i}/{len(qs)}] {q}\n  -> ").strip()
                if response:          # blank = skip → YAML default will be applied
                    ans[q] = response
            except (KeyboardInterrupt, EOFError):
                break
        print()
        graph.update_state(_cfg(tid), {"answers": ans}, as_node="agent2_qa_merge")

    elif waiting:
        print("\n  Skipping Q&A — YAML defaults will be applied.")
        graph.update_state(_cfg(tid), {"answers": {}}, as_node="agent2_qa_merge")

    # S3 → S6: normalizer → generator → validator → orchestration
    if waiting or not st.get("bundle_path"):
        print("-" * 60)
        print("  Pipeline running — this may take a minute...")
        print("-" * 60)
        await _stream_graph(None, _cfg(tid))

    # Results
    st       = _st(tid)
    decision = st.get("decision", "ESCALATED")
    label    = {"PASS": "[PASS]", "WARN": "[WARN]"}.get(decision, "[FAIL]")

    print()
    print("=" * 60)
    print(f"  Result: {label} {decision}")
    print("=" * 60)

    findings = st.get("findings", [])
    if findings:
        print()
        for f in findings:
            sev = f["severity"].upper()
            print(f"  [Layer {f['layer']}][AWS] {sev}: {f['message']}")

    if st.get("bundle_path"):
        print()
        print(f"  Bundle : {st['bundle_path']}")
        print(f"  Files  :")
        for f in sorted(st.get("files", {})):
            print(f"    - {f}")
    else:
        print()
        print("  [ESCALATED] See output/files/ESCALATION.md")
    print()

if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        asyncio.run(_cli())
    else:
        uvicorn.run("main:app", host=config.SERVER_HOST, port=config.SERVER_PORT, reload=True)