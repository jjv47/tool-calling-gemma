# agent.py: fine-tuned model plans, validator checks, Python acts, base model answers
import json
import sys
import urllib.request
from pathlib import Path
from mlx_lm import load, generate

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))
from tools import TOOLS

SERVICE = "http://localhost:8000/v1/tool_calls"
responder, rtok = load(str(ROOT / "models" / "base-8bit"))

def plan(query):
    body = json.dumps({"tools": [t["definition"] for t in TOOLS.values()], "query": query}).encode()
    req = urllib.request.Request(SERVICE, data=body, headers={"Content-Type": "application/json"})
    p = json.load(urllib.request.urlopen(req))
    print(f"  [plan: {p['status']}, {p['latency_ms']} ms] {json.dumps(p['calls'])}")
    return p

def execute(call):
    try:
        return TOOLS[call["name"]]["fn"](**call["arguments"])
    except Exception as e:                       # tool failures become results, not crashes
        return {"error": f"{type(e).__name__}: {e}"}

def respond(query, results):
    prompt = (f"User request: {query}\n\nTool results (JSON):\n{json.dumps(results, ensure_ascii=False)}\n\n"
              "Reply directly to the user, addressing them as 'you', in one or two short sentences, "
              "using only these results. If a result contains an error or was skipped, say so plainly.")
    text = rtok.apply_chat_template([{"role": "user", "content": prompt}],
                                    tokenize=False, add_generation_prompt=True)
    ids = rtok.encode(text, add_special_tokens=False)
    return generate(responder, rtok, prompt=ids, max_tokens=150).strip()

def handle(query):
    # PLAN + CHECK
    p = plan(query)
    if p["status"] == "needs_review":
        print("  [guardrail] " + "; ".join(p["warnings"]))
        extra = input("Agent: I'm missing some details for that. Could you provide them? > ").strip()
        if not extra:
            return "Okay, I won't run that."
        query = f"{query} ({extra})"
        p = plan(query)
        if p["status"] == "needs_review":
            return "I still don't have enough information to do that safely."
    if p["status"] == "invalid":
        return "Sorry, I couldn't work out a valid way to do that: " + "; ".join(p["issues"])

    # ACT + OBSERVE
    results = []
    for call in p["calls"]:
        if TOOLS[call["name"]]["kind"] == "action":
            ok = input(f"Agent: Run {call['name']} with {json.dumps(call['arguments'])}? [y/N] > ")
            if ok.strip().lower() != "y":
                results.append({"tool": call["name"], "skipped": "user declined"})
                continue
        results.append({"tool": call["name"], "result": execute(call)})
    for r in results:
        print(f"  [tool] {json.dumps(r, ensure_ascii=False)}")

    # RESPOND
    return respond(query, results)

if __name__ == "__main__":
    print("Tool-calling agent. Ctrl+C to quit.")
    while True:
        q = input("\nYou: ").strip()
        if q:
            print("Agent:", handle(q))