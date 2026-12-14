# eval_guardrail.py: how well does the validation layer separate right calls from wrong ones?
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "eval"), str(ROOT / "serve")]
from metrics import parse_calls
from validate import validate_calls

p = argparse.ArgumentParser()
p.add_argument("--run", default="fused_8bit_valid_eval")
p.add_argument("--split", default="valid_eval")
args = p.parse_args()

meta = {r["meta"]["id"]: r["meta"]
        for r in map(json.loads, open(ROOT / "data/processed" / f"{args.split}.jsonl"))}
results = [json.loads(l) for l in open(ROOT / "results" / f"{args.run}.jsonl")]

table, false_alarms = Counter(), []
for r in results:
    m = meta[r["id"]]
    calls, _ = parse_calls(r["pred"])
    if calls is None:
        status, msgs = "invalid", ["unparseable"]
    else:
        issues, warnings = validate_calls(calls, m["tools"], m["query"])
        status = "invalid" if issues else ("needs_review" if warnings else "ok")
        msgs = issues + warnings
    truth = "correct" if r["exact_match"] else "wrong"
    table[(status, truth)] += 1
    if status != "ok" and truth == "correct":
        false_alarms.append((m["query"], msgs))

print(f"{'status':14s} {'correct':>8s} {'wrong':>8s}")
for s in ("ok", "needs_review", "invalid"):
    print(f"{s:14s} {table[(s, 'correct')]:8d} {table[(s, 'wrong')]:8d}")

n_wrong   = sum(v for (s, t), v in table.items() if t == "wrong")
n_correct = sum(v for (s, t), v in table.items() if t == "correct")
caught    = n_wrong - table[("ok", "wrong")]
flagged   = sum(v for (s, t), v in table.items() if s != "ok")
print(f"\nWrong calls caught (recall)      : {caught}/{n_wrong} = {caught / max(n_wrong, 1):.0%}")
print(f"Flags that were wrong (precision) : {caught}/{flagged} = {caught / max(flagged, 1):.0%}")
print(f"Correct calls flagged (false alarm): {n_correct - table[('ok', 'correct')]}/{n_correct}")
print(f"Wrong calls that would run silently: {table[('ok', 'wrong')]}")

print("\n=== Up to 5 false alarms (flagged, but the gold says correct) ===")
for query, msgs in false_alarms[:5]:
    print(f"- {query[:120]}\n    {msgs[0]}")