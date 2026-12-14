# explore_dataset.py: understand the xLAM dataset before using it
import json
import random
from collections import Counter
from datasets import load_dataset
from transformers import AutoTokenizer

ds  = load_dataset("Salesforce/xlam-function-calling-60k", split="train")
tok = AutoTokenizer.from_pretrained("google/gemma-2-2b-it")

def as_list(x):
    # some versions store tools/answers as JSON strings
    return json.loads(x) if isinstance(x, str) else x

# --- Part A: one raw example ---
print(f"Rows: {len(ds):,}")
print("Columns:", ds.column_names)
ex = ds[0]
print("\n=== Example 0 ===")
print("QUERY  :", ex["query"])
print("TOOLS  :", json.dumps(as_list(ex["tools"]), indent=2)[:800], "...")
print("ANSWERS:", json.dumps(as_list(ex["answers"])))

# --- Part B: variety ---
n_tools = Counter(len(as_list(r["tools"]))   for r in ds)
n_calls = Counter(len(as_list(r["answers"])) for r in ds)
print("\n=== Tools offered per example ===")
for k in sorted(n_tools): print(f"{k:2d} tools : {n_tools[k]:6,}")
print("\n=== Tool calls per answer ===")
for k in sorted(n_calls): print(f"{k:2d} calls : {n_calls[k]:6,}  ({n_calls[k]/len(ds):.1%})")

# --- Part C: token lengths (on a random sample, for speed) ---
random.seed(0)
sample = ds.select(random.sample(range(len(ds)), 2000))
lengths = []
for r in sample:
    tools  = json.dumps(as_list(r["tools"]),   separators=(",", ":"))
    answer = json.dumps(as_list(r["answers"]), separators=(",", ":"))
    user   = f"You have access to these tools:\n{tools}\n\nRequest: {r['query']}"
    msgs   = [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]
    text = tok.apply_chat_template(msgs, tokenize=False)
    lengths.append(len(tok.encode(text, add_special_tokens=False)))
lengths.sort()
pct = lambda p: lengths[int(p / 100 * (len(lengths) - 1))]
print("\n=== Tokens per full example (prompt + answer) ===")
for p in (50, 90, 95, 99):
    print(f"p{p:<3}: {pct(p):5,}")
print(f"max : {lengths[-1]:5,}")
for limit in (512, 1024, 2048):
    share = sum(l <= limit for l in lengths) / len(lengths)
    print(f"fits in {limit:5,} tokens: {share:.1%}")