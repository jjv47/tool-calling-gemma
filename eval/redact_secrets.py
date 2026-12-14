# redact_secrets.py: replace token-like strings in results/ before publishing
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}")

total = 0
for path in sorted((ROOT / "results").glob("*")):
    text = path.read_text()
    new, n = TOKEN.subn("<REDACTED_GITHUB_TOKEN>", text)
    if n:
        path.write_text(new)
        total += n
        print(f"{path.name}: {n} redacted")
print(f"Total: {total}")