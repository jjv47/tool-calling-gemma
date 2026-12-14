# inspect_tokenizer.py: how Gemma turns text, JSON and chats into tokens
import json
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("google/gemma-2-2b-it")

def show(label, text):
    ids = tok.encode(text, add_special_tokens=False)
    pieces = tok.convert_ids_to_tokens(ids)
    print(f"\n--- {label}: {len(ids)} tokens ---")
    print(pieces)

# --- Part A: plain text in different languages ---
print("Vocab size:", tok.vocab_size)
show("English", "What's the weather in Pune right now?")
show("Hindi",   "पुणे में अभी मौसम कैसा है?")
show("Code",    "def get_weather(city: str) -> dict:")

# --- Part B: the same tool call written two ways ---
call = {"name": "get_weather", "arguments": {"city": "Pune", "unit": "celsius"}}
compact = json.dumps(call, separators=(",", ":"))
pretty  = json.dumps(call, indent=2)
show("JSON compact", compact)
show("JSON pretty",  pretty)

# --- Part C: special tokens ---
print("\nBOS:", tok.bos_token, tok.bos_token_id)
print("EOS:", tok.eos_token, tok.eos_token_id)
for t in ["<start_of_turn>", "<end_of_turn>"]:
    print(f"{t} -> id {tok.convert_tokens_to_ids(t)}")

# --- Part D: the chat template ---
messages = [
    {"role": "user",      "content": "What's the weather in Pune?"},
    {"role": "assistant", "content": compact},
]
text = tok.apply_chat_template(messages, tokenize=False)
print("\n=== What the model actually sees ===")
print(text)

# --- Part E: does Gemma 2 accept a system message? ---
try:
    tok.apply_chat_template(
        [{"role": "system", "content": "You are a helpful assistant."}] + messages,
        tokenize=False,
    )
    print("\nSystem role: accepted")
except Exception as e:
    print("\nSystem role error:", e)