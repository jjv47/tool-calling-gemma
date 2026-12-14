# Fine-tuning Gemma 2 2B for Tool Calling on a 16 GB Laptop

A small open model, fine-tuned with LoRA on a MacBook Air, that turns a user request plus a list of tool definitions into correct JSON tool calls — including for tools it never saw in training. Packaged as a validated API service and a working agent that calls real tools.

| | Before (base Gemma 2 2B) | After (LoRA, 8-bit deployed) |
|---|---|---|
| Exact-match accuracy, **tools unseen in training** | 58.3% | **77.3%** |
| Exact-match accuracy, tools seen in training | 60.0% | **73.7%** |
| Valid JSON output (strict) | 3.0% | **99.7%** |
| Median latency per request | — | **1.10 s** |
| Memory | — | **3.4 GB** |

Improvements are significant on both test sets (McNemar test, p < 0.001). All numbers are on held-out test sets that played no part in any decision.

---

## What it does

```
User: "What's the weather in Delhi and Mumbai in fahrenheit?"

  [plan: ok, 1202 ms] [{"name":"get_weather","arguments":{"city":"Delhi","unit":"fahrenheit"}},
                       {"name":"get_weather","arguments":{"city":"Mumbai","unit":"fahrenheit"}}]
  [tool] {"city":"Delhi","temperature":64.9,"unit":"fahrenheit", ...}
  [tool] {"city":"Mumbai","temperature":86.9,"unit":"fahrenheit", ...}

Agent: The weather in Delhi is 64.9 degrees Fahrenheit, and in Mumbai it is 86.9 degrees Fahrenheit.
```

When information is missing, the agent asks instead of inventing it:

```
User: "What's my BNB balance on testnet?"

  [plan: needs_review] [{"name":"account_balance","arguments":{"address":"my_wallet_address", ...}}]
  [guardrail] 'address'='my_wallet_address' is not in the request (possibly invented)

Agent: I'm missing some details for that. Could you provide them? > 0xabc123def456
  [plan: ok] [{"name":"account_balance","arguments":{"address":"0xabc123def456","network":"testnet"}}]
```

---

## Approach

**Model:** `google/gemma-2-2b-it` (2.61B parameters), fine-tuned with LoRA using [MLX](https://github.com/ml-explore/mlx) on a MacBook Air (Apple M5, 16 GB).

**Data:** [Salesforce xLAM function-calling-60k](https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k) (CC-BY-4.0).
- Cleaned: removed 1,816 duplicate queries and 524 examples over 1,024 tokens → 57,660 examples.
- **Split by tool, not by example:** 359 of 3,599 tools (10%) were held out entirely. Any example offering a held-out tool was excluded from training. This gives two test sets:
  - `test_seen` (300): new requests, tools seen in training
  - `test_unseen` (300): tools the model never saw
- Train 5,000 / validation 300 / test 300 + 300. Fixed seed; leakage checked with assertions.

**Prompt format:** Gemma 2 has no system role, so the instruction and tool definitions go in the user turn. A single module (`data/prompt.py`) defines the format and is used by training, evaluation and serving. Output is always a compact JSON list of calls (18 tokens vs 39 for indented JSON).

**Training configuration:**

| Setting | Value | Reason |
|---|---|---|
| LoRA targets | q, k, v, o projections, all 26 layers | 3.2M trainable params (0.12%) |
| Rank / scale | 8 / 20 | MLX defaults |
| Learning rate | 1e-5, constant | |
| Batch | 1 × 4 gradient accumulation | Batch of 4 ran out of memory: output logits over a 256k vocabulary cost ~4 GB at 1,024 tokens |
| Loss masking | Answer tokens + `<end_of_turn>` only | Model learns to write calls and to stop |
| Max sequence length | 1,024 | Covers 99.4% of examples |
| Iterations | 5,000 (1 epoch) | ~2 hours on the laptop |

---

## Results

### Test sets (final, reported once)

| Model | test_seen | test_unseen | strict JSON (seen / unseen) |
|---|---|---|---|
| Base Gemma 2 2B (prompted) | 60.0% | 58.3% | 2.3% / 3.0% |
| LoRA, bf16 | 74.0% | 76.7% | 98.7% / 99.7% |
| **LoRA, fused + 8-bit (deployed)** | **73.7%** | **77.3%** | **99.0% / 99.7%** |

- Base → LoRA: fixes 55 / breaks 13 (seen), fixes 61 / breaks 6 (unseen); p < 0.001 on both.
- **No gap between seen and unseen tools:** the model learned the skill of reading tool definitions, not a memorised tool list.
- 8-bit vs bf16: 3 disagreements in 600 test examples, so quantization is effectively lossless.

### Metrics

Each prediction is scored in layers: strict JSON → parseable → correct tool names (as a multiset) → **exact match** (correct tools and arguments; call order ignored, argument types strict). Comparisons between models use a paired McNemar test on the same examples.

### Experiments (validation set — used for decisions, so slightly optimistic)

| Experiment | exact match | Finding |
|---|---|---|
| Base model | 51.3% | |
| LoRA, checkpoint at 1,000 iterations | 68.3% | Most of the gain comes early (format) |
| LoRA, 2,000 / 3,000 / 4,000 iterations | 68.0 / 70.7 / 72.0% | |
| **LoRA, 5,000 iterations (run1)** | **74.3%** | Significantly better than 1,000 (p = 0.002); 4,000 → 5,000 not significant (p = 0.19) |
| + MLP adapters (3.25× trainable params) | 72.3% | No significant difference (p = 0.36), suggesting adapter capacity is not the bottleneck |
| Fused bf16 | 74.3% | Matches run1 (2 rounding flips in 300) |
| 8-bit | 73.7% | Lossless (2 disagreements) |
| 4-bit | 71.3% | −3.0 points, 15 breaks vs 6 fixes, p = 0.08: a probable small loss |

Validation loss was lowest at 3,500–4,000 iterations, but accuracy was highest at 5,000. Checkpoints were chosen by accuracy.

### Speed and memory (MacBook Air M5, 16 GB; median of 30 requests)

| Version | Disk | Peak memory | Prompt processing | Generation | Median latency | p90 latency |
|---|---|---|---|---|---|---|
| bf16 | 4.9 GiB | 5.76 GB | 1,525 tok/s | 24.0 tok/s | 1.84 s | 2.67 s |
| **8-bit** | **2.6 GiB** | **3.40 GB** | **1,724 tok/s** | **42.9 tok/s** | **1.10 s** | **1.63 s** |
| 4-bit | 1.4 GiB | 2.21 GB | 1,413 tok/s | 65.6 tok/s | 0.86 s | 1.18 s |

Generation is memory-bandwidth bound: size × generation speed is roughly constant for bf16 and 8-bit (~120 GB/s). Prompt processing is compute bound and barely changes with quantization. 8-bit was deployed: lossless, 1.7× faster than bf16.

---

## Error analysis

Failures were sorted automatically into categories (validation set, number of examples):

| Mistake | Base | Fine-tuned |
|---|---|---|
| Unparseable output | 32 | 2 |
| Extra (unrequested) argument | 40 | 13 |
| Wrong type / format | 18 | 3 |
| Wrong number of calls | 13 | 4 |
| Wrong value | 57 | 43 |
| Missing argument | 14 | **27** |

Fine-tuning removed formatting and convention errors almost entirely. "Missing argument" increased: the model learned to omit optional arguments and sometimes over-applies this to arguments the user did request.

### Label audit

20 random "right tool, wrong arguments" failures were reviewed by hand:

| Verdict | Count |
|---|---|
| Model wrong | 7 |
| Needs computation (e.g. UTC+2 → 7200 seconds) | 1 |
| Gold answer wrong (e.g. `"num": "int('121')"`, invented IDs) | 4 |
| Ambiguous (e.g. `%20` vs `+`, `Charizard` vs `charizard`) | 8 |

About 60% of remaining failures are not clear model errors, which puts a realistic ceiling for this benchmark at roughly 85–95%. The audit also showed the dataset teaches **invented values**: when a request lacks an ID or address, gold answers often make one up, and the model learned to do the same.

---

## Serving and guardrails

`serve/app.py` is a FastAPI service that loads the 8-bit model once, builds every prompt with the shared prompt module, and validates every call before returning it:

| Status | Meaning |
|---|---|
| `ok` | Well-formed; identifier-like values all come from the request |
| `needs_review` | Well-formed, but a value looks invented (an ID or placeholder not present in the request) |
| `invalid` | Unknown tool or argument, wrong type, missing required argument, or unparseable |

Grounding compares information, not characters: `"$20,000"` matches `20000`, `"50 billion"` matches `50000000000`, `"January 2022"` matches `2022-01`.

**Guardrail evaluation** (rules tuned on validation, measured once on test_unseen):

| | Validation | Test (unseen tools) |
|---|---|---|
| Precision (flags that were real errors) | 79% | **91%** |
| False alarms on correct calls | 1.8% | **0.9%** |
| Recall (wrong calls caught) | 19% | **29%** |

The guardrail targets invented values specifically. Well-formed but wrong calls (e.g. `region: "BR"` for "British") need other defences; the agent asks for confirmation before any action tool.

## Agent

`agent/agent.py` runs a plan → check → act → respond loop:
- The **fine-tuned model** plans tool calls through the service.
- `needs_review` → the agent asks the user for the missing detail and plans again.
- **Action tools** (e.g. `book_meeting`) require user confirmation; read tools run directly.
- Tool errors are returned as results, not crashes.
- The **base Gemma model (8-bit)** writes the final answer from the tool results.
- A `date_to_unix_ms` tool handles timestamp conversion, which the model cannot do reliably on its own.

Tools: `get_weather` (live, Open-Meteo), `date_to_unix_ms`, `book_meeting` (mock), `account_balance` (mock).

---

## Limitations

- **Single step:** the agent cannot use one tool's result to decide the next call, and has no memory between turns.
- **World knowledge:** a 2B model gets tickers and region codes wrong (`BABA` instead of `9988.HK`); fine-tuning does not add knowledge.
- **Over-omission:** the model sometimes drops arguments the user explicitly asked for.
- **Benchmark noise:** about 60% of audited failures are label errors or ambiguous; exact match understates real quality.
- **Guardrail scope:** 29% recall; it cannot catch plausible but wrong values. "Required" is inferred from the absence of a default, which the dataset does not always follow.
- **Statistics:** 300 examples per split; differences under ~5 points between separate splits are within noise.

---

## Repository layout

```
analysis/   parameter count and memory estimate, model and tokenizer inspection
data/       dataset exploration, prompt format (prompt.py), dataset builder
train/      LoRA configs (run1, run2), checkpoint splitter
eval/       evaluation, metrics, comparison (McNemar), error analysis, audit, benchmark
serve/      validation layer, FastAPI service, guardrail evaluation
agent/      tools and agent loop
results/    predictions, training logs, audit
```

## Reproduce

```bash
conda create -n gemma python=3.12 -y && conda activate gemma
pip install mlx-lm datasets fastapi uvicorn
hf auth login                      # accept the Gemma licence and the xLAM dataset terms first

python data/build_dataset.py
python eval/run_eval.py --split valid_eval                          # baseline
mlx_lm.lora --config train/lora_run1.yaml                           # ~2 h
python eval/run_eval.py --split valid_eval --adapter adapters/run1 --tag run1

mlx_lm.fuse --model google/gemma-2-2b-it --adapter-path adapters/run1 --save-path models/toolcall-bf16
mlx_lm.convert --hf-path models/toolcall-bf16 --mlx-path models/toolcall-8bit -q --q-bits 8 --q-group-size 64
mlx_lm.convert --hf-path google/gemma-2-2b-it --mlx-path models/base-8bit -q --q-bits 8 --q-group-size 64

uvicorn app:app --app-dir serve --port 8000                         # terminal 1
python agent/agent.py                                               # terminal 2
```

## Acknowledgements

- Dataset: Salesforce, [xLAM function-calling-60k](https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k), CC-BY-4.0.
- Model: Google, Gemma 2, used under the [Gemma Terms of Use](https://ai.google.dev/gemma/terms).
- Training and inference: Apple [MLX](https://github.com/ml-explore/mlx) and `mlx-lm`.
- Weather data: [Open-Meteo](https://open-meteo.com/).
