# mem_estimate.py: count Gemma 2 2B's parameters and estimate training memory

# --- Part A: Gemma 2 2B's shape ---
vocab_size        = 256_000  # how many different tokens the model knows
hidden_size       = 2_304    # length of the vector that represents each token
num_layers        = 26       # number of transformer blocks stacked on top of each other
num_q_heads       = 8        # attention heads for queries
num_kv_heads      = 4        # attention heads for keys and values (GQA)
head_dim          = 256      # size of each head
intermediate_size = 9_216    # inner width of the MLP (4 x hidden_size)

# --- Part B: attention, per layer ---
q_proj = hidden_size * (num_q_heads  * head_dim)   # 2304 -> 2048
k_proj = hidden_size * (num_kv_heads * head_dim)   # 2304 -> 1024
v_proj = hidden_size * (num_kv_heads * head_dim)   # 2304 -> 1024
o_proj = (num_q_heads * head_dim) * hidden_size    # 2048 -> 2304
attention = q_proj + k_proj + v_proj + o_proj

# --- Part C: MLP, per layer (gated: three matrices) ---
gate_proj = hidden_size * intermediate_size
up_proj   = hidden_size * intermediate_size
down_proj = intermediate_size * hidden_size
mlp = gate_proj + up_proj + down_proj

# --- Part D: RMSNorm, 4 per layer in Gemma 2 ---
norms = 4 * hidden_size

per_layer  = attention + mlp + norms
all_layers = per_layer * num_layers

# --- Part E: embedding table (shared with the output layer) ---
embedding  = vocab_size * hidden_size
final_norm = hidden_size

total = all_layers + embedding + final_norm

print("=== Gemma 2 2B parameter count ===")
print(f"Attention per layer : {attention:>15,}")
print(f"MLP per layer       : {mlp:>15,}")
print(f"Norms per layer     : {norms:>15,}")
print(f"One full layer      : {per_layer:>15,}")
print(f"All {num_layers} layers       : {all_layers:>15,}")
print(f"Embedding table     : {embedding:>15,}  ({embedding/total:.1%} of model)")
print(f"TOTAL               : {total:>15,}")

# --- Part F: training memory (weights + optimizer only, no activations) ---
GB = 1e9
print()
print("=== Memory estimate (excluding activations) ===")
print(f"Full fine-tune  (~16 bytes/param): {total*16/GB:5.1f} GB")
print(f"LoRA  - frozen bf16 weights      : {total*2/GB:5.1f} GB")
print(f"QLoRA - frozen 4-bit weights     : {total*0.5/GB:5.1f} GB")

# --- Part G: LoRA adapters, rank 8 on Q and V in every layer ---
r = 8
lora_q = r * (hidden_size + num_q_heads  * head_dim)
lora_v = r * (hidden_size + num_kv_heads * head_dim)
lora_total = (lora_q + lora_v) * num_layers

print()
print("=== LoRA adapter size ===")
print(f"Trainable params (r=8, Q+V)      : {lora_total:,}  ({lora_total/total:.3%} of model)")
print(f"Adapter training memory (~16 B/p): {lora_total*16/1e6:5.1f} MB")