# benchmark.py: latency, speed and memory on real prompts
import argparse
import json
import statistics
import time
from pathlib import Path
from mlx_lm import load, stream_generate

ROOT = Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--adapter", default=None)
p.add_argument("-n", type=int, default=30)
args = p.parse_args()

model, tok = load(args.model, adapter_path=args.adapter)
rows = [json.loads(l) for l in open(ROOT / "data/processed/valid_eval.jsonl")][: args.n]

def prompt_ids(r):
    text = tok.apply_chat_template(r["messages"][:1], tokenize=False, add_generation_prompt=True)
    return tok.encode(text, add_special_tokens=False)

# warm-up: the first request includes one-time setup, so don't time it
for _ in stream_generate(model, tok, prompt=prompt_ids(rows[0]), max_tokens=20):
    pass

latency, prefill_tps, decode_tps, peak = [], [], [], 0.0
for r in rows:
    t0 = time.perf_counter()
    for resp in stream_generate(model, tok, prompt=prompt_ids(r), max_tokens=256):
        pass
    latency.append(time.perf_counter() - t0)
    prefill_tps.append(resp.prompt_tps)        # prompt processing speed
    decode_tps.append(resp.generation_tps)     # new-token generation speed
    peak = max(peak, resp.peak_memory)

latency.sort()
print(f"=== {args.model}{' + ' + args.adapter if args.adapter else ''} ({len(rows)} requests) ===")
print(f"Latency per request : median {statistics.median(latency):.2f}s, "
      f"p90 {latency[int(0.9 * len(latency)) - 1]:.2f}s")
print(f"Prompt processing   : {statistics.median(prefill_tps):.0f} tokens/s")
print(f"Generation          : {statistics.median(decode_tps):.1f} tokens/s")
print(f"Peak memory         : {peak:.2f} GB")