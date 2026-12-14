# rescore.py: re-apply metrics.py to every saved prediction (no model needed)
import json
from pathlib import Path
from metrics import score

ROOT = Path(__file__).resolve().parent.parent

for path in sorted((ROOT / "results").glob("*.jsonl")):
    rows = [json.loads(line) for line in open(path)]
    if not rows:
        continue
    changed = 0
    for r in rows:
        new = score(r["pred"], r["gold"])
        changed += new["exact_match"] != r["exact_match"]
        r.update(new)
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{path.stem:32s} exact_match changed on {changed} rows")