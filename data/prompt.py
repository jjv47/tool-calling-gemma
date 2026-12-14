# prompt.py: the ONE place the prompt layout is defined.
# Training, evaluation and serving all import from here.
import json

INSTRUCTION = (
    "You are a function-calling assistant. Given the tools below and a user request, "
    'respond ONLY with a JSON list of tool calls, each with "name" and "arguments".'
)

def compact(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)

def build_user_prompt(tools, query):
    return f"{INSTRUCTION}\n\nTools:\n{compact(tools)}\n\nRequest: {query}"