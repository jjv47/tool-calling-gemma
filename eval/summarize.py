# summarize.py: one table comparing every run saved in results/
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ("strict_json", "parsed", "names_match", "exact_match")

print(f"{'run':32s} {'n':>4s} " + " ".join(f"{k:>12s}" for k in KEYS))
for path in sorted((ROOT / "results").glob("*.jsonl")):
    rows = [json.loads(line) for line in open(path)]
    n = len(rows)
    if n == 0:
        print(f"{path.stem:32s}  (empty: run crashed or was interrupted)"); continue
    print(f"{path.stem:32s} {n:4d} "
          + " ".join(f"{sum(r[k] for r in rows) / n:12.1%}" for k in KEYS))