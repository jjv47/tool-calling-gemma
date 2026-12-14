# app.py: HTTP service for the fine-tuned tool-calling model
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "data"), str(ROOT / "eval")]   # reuse the prompt layout + parser

from fastapi import FastAPI
from pydantic import BaseModel
from mlx_lm import load, generate
from prompt import build_user_prompt
from metrics import parse_calls
from validate import validate_calls

MODEL_PATH = str(ROOT / "models" / "toolcall-8bit")
model, tok = load(MODEL_PATH)          # load once at startup
lock = threading.Lock()                # one model, one GPU: one request at a time
app = FastAPI(title="Gemma tool-calling service")

class ToolCallRequest(BaseModel):
    tools: list[dict]
    query: str

@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_PATH}

@app.post("/v1/tool_calls")
def tool_calls(req: ToolCallRequest):
    messages = [{"role": "user", "content": build_user_prompt(req.tools, req.query)}]
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    ids = tok.encode(text, add_special_tokens=False)

    t0 = time.perf_counter()
    with lock:
        raw = generate(model, tok, prompt=ids, max_tokens=256)
    latency_ms = round((time.perf_counter() - t0) * 1000)

    calls, _ = parse_calls(raw)
    if calls is None:
        return {"status": "invalid", "calls": [], "warnings": [],
                "issues": ["model output is not a valid list of tool calls"],
                "raw": raw, "latency_ms": latency_ms}

    issues, warnings = validate_calls(calls, req.tools, req.query)
    status = "invalid" if issues else ("needs_review" if warnings else "ok")
    return {"status": status, "calls": calls, "issues": issues,
            "warnings": warnings, "raw": raw, "latency_ms": latency_ms}