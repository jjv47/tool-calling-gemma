# validate.py: check the model's tool calls against the tool definitions before anything runs
import re

TYPE_CHECKS = {
    "int":   lambda v: isinstance(v, int) and not isinstance(v, bool),
    "float": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "str":   lambda v: isinstance(v, str),
    "bool":  lambda v: isinstance(v, bool),
    "list":  lambda v: isinstance(v, list),
    "dict":  lambda v: isinstance(v, dict),
}

# NEW: word-style placeholders a model writes when the value is missing
PLACEHOLDER = re.compile(
    r"^(your|my|user)[ _-]|<[^>]+>|\bexample\b|placeholder|\bxxx+|\btbd\b|insert|_here\b|^(none|null|unknown)$",
    re.IGNORECASE,
)
# numbers as people write them: "20,000", "4.5", "50 billion", "12k"
NUM_IN_TEXT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|million|billion|bn|m)?\b", re.IGNORECASE)
SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}
DATE_LIKE = re.compile(r"^(\d{4})-?\d{2}(-?\d{2})?$")   # 2019-01, 2019-01-01, 20190101
def _numbers_in(text):
    out = set()
    for num, unit in NUM_IN_TEXT.findall(text):
        try:
            x = float(num.replace(",", ""))
        except ValueError:
            continue
        out.add(x)
        if unit:
            out.add(x * SCALE[unit.lower()])
    return out


def _base_type(type_str):
    """'int, optional' -> 'int', 'List[int]' -> 'list'; None if unknown."""
    t = type_str.split(",")[0].strip().lower()
    if t.startswith("list"):
        return "list"
    if t.startswith("dict"):
        return "dict"
    return t if t in TYPE_CHECKS else None

def _is_optional(spec):
    return "default" in spec or "optional" in str(spec.get("type", "")).lower()

def _norm(x):
    return re.sub(r"\s+", "", str(x).lower())

def _looks_like_identifier(value):
    """IDs, addresses, big numbers: values a model should copy from the request, never invent."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return abs(value) >= 1000
    if isinstance(value, str):
        return len(value) >= 5 and any(ch.isdigit() for ch in value) and not any(ch.isspace() for ch in value)
    return False

def _looks_like_placeholder(value):                                   # NEW
    return isinstance(value, str) and bool(PLACEHOLDER.search(value))

def _grounded(value, query, spec):
    """True if the value's information comes from the request or is the tool's own default."""
    if "default" in spec and _norm(spec["default"]) == _norm(value):
        return True
    if _norm(value) in _norm(query):
        return True
    # same number, different writing: "$20,000" -> 20000, "50 billion" -> 50000000000
    try:
        if float(str(value).replace(",", "")) in _numbers_in(query):
            return True
    except ValueError:
        pass
    # dates get reworded ("start of 2019" -> 2019-01-01): accept if the year is in the request
    m = DATE_LIKE.match(str(value))
    if m and 1900 <= int(m.group(1)) <= 2100 and m.group(1) in query:
        return True
    return False

def validate_calls(calls, tools, query):
    defs = {t["name"]: t.get("parameters", {}) for t in tools}
    issues, warnings = [], []
    for i, call in enumerate(calls, 1):
        name, args = call["name"], call["arguments"]
        where = f"call {i} ({name})"
        if name not in defs:
            issues.append(f"{where}: unknown tool")
            continue
        params = defs[name]
        for arg, value in args.items():
            if arg not in params:
                issues.append(f"{where}: unknown argument '{arg}'")
                continue
            expected = _base_type(str(params[arg].get("type", "")))
            if expected and not TYPE_CHECKS[expected](value):
                issues.append(f"{where}: '{arg}' should be {expected}, got {type(value).__name__}")
            # CHANGED: flag identifiers AND placeholders that don't come from the request
            suspicious = _looks_like_identifier(value) or _looks_like_placeholder(value)
            if suspicious and not _grounded(value, query, params[arg]):
                warnings.append(f"{where}: '{arg}'={value!r} is not in the request (possibly invented)")
        for arg, spec in params.items():
            if arg not in args and not _is_optional(spec):
                issues.append(f"{where}: required argument '{arg}' is missing")
    return issues, warnings