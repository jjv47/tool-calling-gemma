# inspect_model.py: load Gemma 2 2B and check our parameter count against the real weights
import mlx.core as mx
from mlx.utils import tree_flatten
from mlx_lm import load

model, tokenizer = load("google/gemma-2-2b-it")

params = tree_flatten(model.parameters())          # list of (name, array)
total = sum(p.size for _, p in params)

print(f"Real parameter count : {total:,}")
print(f"Our estimate         : {2_614_341_888:,}")
print(f"Difference           : {total - 2_614_341_888:,}")

print("\n=== Weights in layer 0 ===")
for name, p in params:
    if ".layers.0." in name:
        print(f"{name:55s} {str(p.shape):18s} {p.dtype}")

print("\n=== Weights outside the layers ===")
for name, p in params:
    if ".layers." not in name:
        print(f"{name:55s} {str(p.shape):18s} {p.dtype}")

print(f"\nPeak memory used: {mx.get_peak_memory() / 1e9:.2f} GB")