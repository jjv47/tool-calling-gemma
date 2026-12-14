# error_analysis.py: sort every failed prediction into a category of mistake
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from metrics import parse_calls

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument("run")   # results file name without .jsonl, e.g. run1_valid_eval
args = p.parse_args()
rows = [json.loads(line) for line in open(ROOT / "results" / f"{args.run}.jsonl")]

def loosely_equal(a, b):
    """True if a and b are the same value written differently ("5" vs 5, "[1,2]" vs [1,2])."""
    if isinstance(a, str):
        try:
            if json.loads(a) == b:
                return True
        except (json.JSONDecodeError, TypeError):
            pass
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()

def argument_errors(pred_args, gold_args):
    errors = set()
    if set(gold_args) - set(pred_args):
        errors.add("missing argument")
    if set(pred_args) - set(gold_args):
        errors.add("extra argument")
    for k in set(pred_args) & set(gold_args):
        if pred_args[k] != gold_args[k]:
            errors.add("wrong type/format" if loosely_equal(pred_args[k], gold_args[k])
                       else "wrong value")
    return errors

def categorize(r):
    calls, _ = parse_calls(r["pred"])
    gold = r["gold"]
    if calls is None:
        return {"unparseable output"}
    if len(calls) != len(gold):
        return {"wrong number of calls"}
    if not r["names_match"]:
        return {"wrong tool"}

    # pair each gold call with the best-matching predicted call of the same tool
    by_name = defaultdict(list)
    for c in calls:
        by_name[c["name"]].append(c["arguments"])
    errors = set()
    for g in gold:
        candidates = by_name[g["name"]]
        best = max(candidates,
                   key=lambda a: sum(a.get(k) == v for k, v in g["arguments"].items()))
        candidates.remove(best)
        errors |= argument_errors(best, g["arguments"])
    return errors or {"other"}

failures = [r for r in rows if not r["exact_match"]]
counts, examples = Counter(), {}
for r in failures:
    for category in categorize(r):
        counts[category] += 1
        examples.setdefault(category, r)

print(f"{args.run}: {len(failures)} failures out of {len(rows)} ({len(failures)/len(rows):.1%})")
print("(one failure can belong to several categories)\n")
for category, n in counts.most_common():
    print(f"{category:24s}: {n:4d}  ({n/len(failures):.0%} of failures)")

print("\n=== One example per category ===")
for category, r in examples.items():
    print(f"\n[{category}]")
    print(f"  PRED: {r['pred'][:300]}")
    print(f"  GOLD: {json.dumps(r['gold'])[:300]}")