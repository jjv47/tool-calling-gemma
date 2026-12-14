# build_dataset.py: clean xLAM, split by tool, write JSONL files for MLX
import json
import random
from collections import Counter
from pathlib import Path
from datasets import load_dataset
from transformers import AutoTokenizer
from prompt import build_user_prompt, compact

SEED = 0
MAX_TOKENS = 1024
N_TRAIN, N_VALID, N_TEST = 5000, 300, 300
HELDOUT_TOOL_FRACTION = 0.10
OUT = Path(__file__).parent / "processed"

random.seed(SEED)
ds  = load_dataset("Salesforce/xlam-function-calling-60k", split="train")
tok = AutoTokenizer.from_pretrained("google/gemma-2-2b-it")

def as_list(x):
    return json.loads(x) if isinstance(x, str) else x

# --- Part A: clean ---
rows, seen_queries, dropped = [], set(), Counter()
for r in ds:
    tools, answers, query = as_list(r["tools"]), as_list(r["answers"]), r["query"].strip()

    if query in seen_queries:
        dropped["duplicate query"] += 1; continue
    tool_names = {t["name"] for t in tools}
    if not answers or any(a["name"] not in tool_names for a in answers):
        dropped["answer uses unknown tool"] += 1; continue

    messages = [
        {"role": "user",      "content": build_user_prompt(tools, query)},
        {"role": "assistant", "content": compact(answers)},
    ]
    text = tok.apply_chat_template(messages, tokenize=False)
    n_tokens = len(tok.encode(text, add_special_tokens=False))
    if n_tokens > MAX_TOKENS:
        dropped["too long"] += 1; continue

    seen_queries.add(query)
    rows.append({"messages": messages,
                 "meta": {"id": r["id"], "query": query, "tools": tools,
                          "answers": answers, "n_tokens": n_tokens}})

# --- Part B: split by tool ---
all_tools = sorted({t["name"] for r in rows for t in r["meta"]["tools"]})
heldout = set(random.sample(all_tools, int(len(all_tools) * HELDOUT_TOOL_FRACTION)))

def offers_heldout(r):
    return any(t["name"] in heldout for t in r["meta"]["tools"])
def calls_heldout(r):
    return any(a["name"] in heldout for a in r["meta"]["answers"])

seen_pool   = [r for r in rows if not offers_heldout(r)]
unseen_pool = [r for r in rows if offers_heldout(r) and calls_heldout(r)]
random.shuffle(seen_pool)
random.shuffle(unseen_pool)

train       = seen_pool[:N_TRAIN]
valid       = seen_pool[N_TRAIN : N_TRAIN + N_VALID]
test_seen   = seen_pool[N_TRAIN + N_VALID : N_TRAIN + N_VALID + N_TEST]
test_unseen = unseen_pool[:N_TEST]

# --- Part C: leakage check ---
train_q = {r["meta"]["query"] for r in train}
for name, split in [("valid", valid), ("test_seen", test_seen), ("test_unseen", test_unseen)]:
    overlap = sum(r["meta"]["query"] in train_q for r in split)
    assert overlap == 0, f"LEAKAGE: {overlap} {name} queries appear in train"
train_tools = {t["name"] for r in train for t in r["meta"]["tools"]}
assert not any(a["name"] in train_tools
               for r in test_unseen for a in r["meta"]["answers"] if a["name"] in heldout)

# --- Part D: write files ---
OUT.mkdir(exist_ok=True)
def write(name, items, keep_meta):
    with open(OUT / f"{name}.jsonl", "w") as f:
        for r in items:
            record = r if keep_meta else {"messages": r["messages"]}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

write("train", train, keep_meta=False)
write("valid", valid, keep_meta=False)
write("valid_eval", valid, keep_meta=True)     # same 300 rows, with gold answers for eval
write("test_seen", test_seen, keep_meta=True)
write("test_unseen", test_unseen, keep_meta=True)

# --- Part E: summary ---
print("=== Cleaning ===")
print(f"Raw rows          : {len(ds):,}")
for reason, n in dropped.items():
    print(f"Dropped ({reason}): {n:,}")
print(f"Clean rows        : {len(rows):,}")

print("\n=== Tool split ===")
print(f"Distinct tools    : {len(all_tools):,}")
print(f"Held-out tools    : {len(heldout):,}")
print(f"Seen pool         : {len(seen_pool):,}")
print(f"Unseen pool       : {len(unseen_pool):,}")

print("\n=== Files written ===")
for name, split in [("train", train), ("valid", valid),
                    ("test_seen", test_seen), ("test_unseen", test_unseen)]:
    avg = sum(r["meta"]["n_tokens"] for r in split) / len(split)
    calls = Counter(min(len(r["meta"]["answers"]), 4) for r in split)
    mix = "  ".join(f"{k}{'+' if k == 4 else ''} calls: {calls[k]/len(split):.0%}"
                    for k in sorted(calls))
    print(f"{name:12s}: {len(split):5,} rows | avg {avg:4.0f} tokens | {mix}")
print("\nLeakage checks passed.")