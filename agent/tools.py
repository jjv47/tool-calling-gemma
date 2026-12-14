# tools.py: Python functions the agent can run, and the definitions the model sees
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone

def _get_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)

def get_weather(city, unit="celsius"):
    geo = _get_json("https://geocoding-api.open-meteo.com/v1/search?"
                    + urllib.parse.urlencode({"name": city, "count": 1}))
    if not geo.get("results"):
        return {"error": f"city '{city}' not found"}
    place = geo["results"][0]
    wx = _get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,wind_speed_10m", "temperature_unit": unit}))
    cur = wx["current"]
    return {"city": place["name"], "country": place.get("country"),
            "temperature": cur["temperature_2m"], "unit": unit, "wind_kmh": cur["wind_speed_10m"]}

def date_to_unix_ms(date):
    dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return {"date": date, "unix_ms": int(dt.timestamp() * 1000)}

MEETINGS = []
def book_meeting(date, time, attendees):
    MEETINGS.append({"date": date, "time": time, "attendees": attendees})
    return {"booked": True, "meeting_id": len(MEETINGS), "date": date, "time": time, "attendees": attendees}

def account_balance(address, network="mainnet"):
    return {"address": address, "network": network, "balance_bnb": 1.2345}   # mock: no real blockchain access

TOOLS = {
    "get_weather": {"fn": get_weather, "kind": "read", "definition": {
        "name": "get_weather", "description": "Get the current weather for a city.",
        "parameters": {"city": {"description": "City name.", "type": "str"},
                       "unit": {"description": "'celsius' or 'fahrenheit'.",
                                "type": "str, optional", "default": "celsius"}}}},
    "date_to_unix_ms": {"fn": date_to_unix_ms, "kind": "read", "definition": {
        "name": "date_to_unix_ms", "description": "Convert a calendar date to a Unix timestamp in milliseconds (UTC midnight).",
        "parameters": {"date": {"description": "Date as YYYY-MM-DD.", "type": "str"}}}},
    "book_meeting": {"fn": book_meeting, "kind": "action", "definition": {
        "name": "book_meeting", "description": "Book a meeting in the calendar.",
        "parameters": {"date": {"description": "Date as YYYY-MM-DD.", "type": "str"},
                       "time": {"description": "Time as HH:MM, 24-hour.", "type": "str"},
                       "attendees": {"description": "Attendee email addresses.", "type": "List[str]"}}}},
    "account_balance": {"fn": account_balance, "kind": "read", "definition": {
        "name": "account_balance", "description": "Get the BNB balance of a wallet address.",
        "parameters": {"address": {"description": "Wallet address.", "type": "str"},
                       "network": {"description": "'mainnet' or 'testnet'.",
                                   "type": "str, optional", "default": "mainnet"}}}},
}