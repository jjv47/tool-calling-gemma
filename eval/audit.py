# audit.py: sample "right tools, wrong arguments" failures for manual review
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument("run", nargs="?", default="run1_valid_eval")
p.add_argument("--split", default="valid_eval")
p.add_argument("-n", type=int, default=20)
args = p.parse_args()

meta = {r["meta"]["id"]: r["meta"]
        for r in map(json.loads, open(ROOT / "data/processed" / f"{args.split}.jsonl"))}
rows = [r for r in map(json.loads, open(ROOT / "results" / f"{args.run}.jsonl"))
        if r["names_match"] and not r["exact_match"]]

random.seed(0)
sample = random.sample(rows, min(args.n, len(rows)))

out = ROOT / "results" / f"audit_{args.run}.md"
with open(out, "w") as f:
    f.write(f"# Audit: {args.run}, right tools but wrong arguments "
            f"({len(sample)} of {len(rows)} sampled)\n\n")
    f.write("Verdicts: MODEL_WRONG | GOLD_WRONG | AMBIGUOUS | NEEDS_COMPUTATION\n\n")
    for i, r in enumerate(sample, 1):
        m = meta[r["id"]]
        used = {c["name"] for c in r["gold"]}
        tools = [t for t in m["tools"] if t["name"] in used]
        f.write(f"## {i}. id {r['id']}\n\n")
        f.write(f"**Request:** {m['query']}\n\n")
        f.write("**Tool definitions:**\n```json\n" + json.dumps(tools, indent=2) + "\n```\n\n")
        f.write(f"**Gold:** `{json.dumps(r['gold'])}`\n\n")
        f.write(f"**Model:** `{r['pred']}`\n\n")
        f.write("**Verdict:** \n\n**Note:** \n\n---\n\n")

print(f"Wrote {len(sample)} cases to {out.relative_to(ROOT)}")