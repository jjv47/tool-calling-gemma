# try_service.py: send test requests to the running service
import json
import urllib.request

URL = "http://localhost:8000/v1/tool_calls"

WEATHER = {"name": "get_weather", "description": "Get current weather for a city.",
           "parameters": {"city": {"description": "City name.", "type": "str"},
                          "unit": {"description": "'celsius' or 'fahrenheit'.",
                                   "type": "str, optional", "default": "celsius"}}}
MEETING = {"name": "book_meeting", "description": "Book a meeting.",
           "parameters": {"date": {"description": "Date as YYYY-MM-DD.", "type": "str"},
                          "time": {"description": "Time as HH:MM, 24-hour.", "type": "str"},
                          "attendees": {"description": "Email addresses.", "type": "List[str]"}}}
BALANCE = {"name": "account_balance", "description": "Get the BNB balance for an address.",
           "parameters": {"address": {"description": "Wallet address.", "type": "str"},
                          "network": {"description": "'mainnet' or 'testnet'.",
                                      "type": "str, optional", "default": "mainnet"}}}

CASES = [
    ("Simple, unseen tool",     [WEATHER],          "What's the weather in Pune and in Delhi, in fahrenheit?"),
    ("Pick the right tool",     [WEATHER, MEETING], "Book a meeting on 2026-12-20 at 15:30 with priya@innovin.ai and sam@innovin.ai."),
    ("Missing information",     [BALANCE],          "What is my BNB balance on testnet?"),
]

for label, tools, query in CASES:
    body = json.dumps({"tools": tools, "query": query}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    resp = json.load(urllib.request.urlopen(req))
    print(f"\n=== {label} ===\nQuery   : {query}")
    print(f"Status  : {resp['status']}  ({resp['latency_ms']} ms)")
    print(f"Calls   : {json.dumps(resp['calls'])}")
    for msg in resp["issues"] + resp["warnings"]:
        print(f"  ! {msg}")