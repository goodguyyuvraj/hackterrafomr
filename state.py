"""Shared state type and LLM helpers.

All agents are AWS-only.  The `providers` field is always ["aws"].
The LLM client uses Azure OpenAI (configured via config.py / env vars).
"""
import json
from typing import TypedDict
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage
import config

llm = AzureChatOpenAI(
    api_key=config.AZURE_OPENAI_API_KEY,
    azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
    azure_deployment=config.AZURE_OPENAI_DEPLOYMENT,
    api_version=config.AZURE_OPENAI_API_VER,
    temperature=0,
)

class State(TypedDict, total=False):
    # inputs
    image_b64:         str
    image_mime:        str
    hint:              str            # optional free-text hint to guide extraction
    providers:         list[str]      # always ["aws"] — AWS is the only supported provider
    # run-scoped output directory — set once in main.py before the graph runs
    # e.g. output/my_diagram/  (CLI) or output/<thread_id>/  (API)
    run_dir:           str
    # agent outputs
    nodes:             list[dict]     # Agent 1 - raw extracted nodes (AWS)
    confidence:        float
    resources:         list[dict]     # Agent 2 - canonicalized AWS TF resources
    questions:         list[str]      # S2b - clarification questions (asked once)
    answers:           dict[str, str] # S2b - user answers (blank = use defaults)
    ir:                dict           # Agent 3 - normalized IR
    files:             dict[str, str] # Agent 4 - 9 TF files
    findings:          list[dict]     # Agent 5 - validation findings
    decision:          str            # PASS | WARN | FAIL
    retries:           int
    bundle_path:       str
    error:             str

async def ask(system: str, user: str, images: list[dict] = []) -> str:
    """Async LLM call. Pass images=[{b64, mime}] for vision input."""
    content = [
        {"type": "image_url", "image_url": {"url": f"data:{i['mime']};base64,{i['b64']}", "detail": "high"}}
        for i in images
    ]
    content += [{"type": "text", "text": user}]
    raw = (await llm.ainvoke([("system", system), HumanMessage(content=content)])).content.strip()
    return raw.split("\n", 1)[1].rsplit("```", 1)[0] if raw.startswith("```") else raw

async def ask_json(system: str, user: str, **kw) -> dict | list:
    return json.loads(await ask(system, user, **kw))
