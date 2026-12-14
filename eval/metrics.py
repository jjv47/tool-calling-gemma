# metrics.py: parse model output and score it against the gold tool calls
import json
import re
from collections import Counter

def _is_call_list(obj):
    return isinstance(obj, list) and all(
        isinstance(c, dict)
        and isinstance(c.get("name"), str)
        and isinstance(c.get("arguments"), dict)
        for c in obj
    )

def parse_calls(text):
    """Return (calls, strict). strict=True if the raw text was already a clean JSON list."""
    raw = text.strip()
    try:
        obj = json.loads(raw)
        if _is_call_list(obj):
            return obj, True
    except json.JSONDecodeError:
        pass
    # lenient: remove ``` fences and look for the first [...] block
    cleaned = re.sub(r"```(?:json)?", "", raw)
    m = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if _is_call_list(obj):
                return obj, False
        except json.JSONDecodeError:
            pass
    return None, False

def _normalize(x):
    """Same number, same form: 2e9 and 2000000000 become identical. Strings are untouched."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, list):
        return [_normalize(v) for v in x]
    if isinstance(x, dict):
        return {k: _normalize(v) for k, v in x.items()}
    return x

def _canon(call):
    return json.dumps({"name": call["name"], "arguments": _normalize(call["arguments"])},
                      sort_keys=True)
def score(pred_text, gold_calls):
    calls, strict = parse_calls(pred_text)
    if calls is None:
        return {"strict_json": 0, "parsed": 0, "names_match": 0, "exact_match": 0}
    names_ok = Counter(c["name"] for c in calls) == Counter(c["name"] for c in gold_calls)
    exact_ok = Counter(map(_canon, calls)) == Counter(map(_canon, gold_calls))
    return {"strict_json": int(strict), "parsed": 1,
            "names_match": int(names_ok), "exact_match": int(exact_ok)}