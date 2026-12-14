# compare.py: is run B really better than run A on the same examples? (McNemar test)
import argparse
import json
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument("a")   # e.g. baseline_valid_eval
p.add_argument("b")   # e.g. run1_valid_eval
args = p.parse_args()

def load(name):
    return {r["id"]: r["exact_match"] for r in map(json.loads, open(ROOT / "results" / f"{name}.jsonl"))}

A, B = load(args.a), load(args.b)
ids = A.keys() & B.keys()
b_fixes  = sum(B[i] and not A[i] for i in ids)   # B right, A wrong
b_breaks = sum(A[i] and not B[i] for i in ids)   # A right, B wrong
n = b_fixes + b_breaks

# two-sided exact binomial test on the examples where they disagree
k = min(b_fixes, b_breaks)
p_value = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0

acc_a = sum(A[i] for i in ids) / len(ids)
acc_b = sum(B[i] for i in ids) / len(ids)
print(f"{args.a}: {acc_a:.1%}   {args.b}: {acc_b:.1%}   difference: {acc_b - acc_a:+.1%}")
print(f"Agree on {len(ids) - n} examples; disagree on {n}")
print(f"  {args.b} fixes {b_fixes}, breaks {b_breaks}")
print(f"  p-value = {p_value:.4f}  ->  "
      + ("difference is real (p < 0.05)" if p_value < 0.05 else "could be noise (p >= 0.05)"))