# run_eval.py: run the model on a test split and score every prediction
import argparse
import json
import time
from collections import Counter
from pathlib import Path
from mlx_lm import load, generate
from metrics import score

ROOT = Path(__file__).resolve().parent.parent
MODEL = "google/gemma-2-2b-it"

p = argparse.ArgumentParser()
p.add_argument("--split", default="test_seen")      # test_seen | test_unseen | valid
p.add_argument("--adapter", default=None)           # LoRA adapter folder (Phase 3+)
p.add_argument("--limit", type=int, default=None)   # evaluate only the first N rows
p.add_argument("--tag", default="baseline")  
p.add_argument("--model", default=MODEL)              # add with the other arguments
 # name for the results file
args = p.parse_args()

model, tok = load(args.model, adapter_path=args.adapter)

rows = [json.loads(line) for line in open(ROOT / "data/processed" / f"{args.split}.jsonl")]
if args.limit:
    rows = rows[: args.limit]

out_path = ROOT / "results" / f"{args.tag}_{args.split}.jsonl"
out_path.parent.mkdir(exist_ok=True)

totals, start = Counter(), time.time()
with open(out_path, "w") as f:
    for i, r in enumerate(rows, 1):
        # prompt = the user turn only; the model must write the answer itself
        text = tok.apply_chat_template(r["messages"][:1], tokenize=False,
                                       add_generation_prompt=True)
        ids = tok.encode(text, add_special_tokens=False)   # template already has <bos>
        pred = generate(model, tok, prompt=ids, max_tokens=256)   # greedy by default

        s = score(pred, r["meta"]["answers"])
        totals.update(s)
        f.write(json.dumps({"id": r["meta"]["id"], "pred": pred,
                            "gold": r["meta"]["answers"], **s}, ensure_ascii=False) + "\n")
        if i % 25 == 0:
            print(f"{i:4d}/{len(rows)}  exact so far: {totals['exact_match']/i:.1%}")

n = len(rows)
if n == 0:
    raise SystemExit(f"No rows in data/processed/{args.split}.jsonl: nothing to evaluate")
print(f"\n=== {args.tag} on {args.split} ({n} examples, {time.time()-start:.0f}s) ===")
for k in ("strict_json", "parsed", "names_match", "exact_match"):
    print(f"{k:12s}: {totals[k]/n:6.1%}")
print(f"Predictions saved to {out_path.relative_to(ROOT)}")