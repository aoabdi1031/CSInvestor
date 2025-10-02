import requests
import urllib.parse

STEAM_API_URL = "https://steamcommunity.com/market/priceoverview/"
APP_ID = 730  

WEARS = [
    "Factory New",
    "Minimal Wear",
    "Field-Tested",
    "Well-Worn",
    "Battle-Scarred"
]


def get_price_from_steam(item_name: str, wear: str) -> float | None:
    """
    Fetch price from Steam. Returns float value (USD) or None if not found.
    """
    market_hash_name = f"{item_name} ({wear})"
    url = (
        f"{STEAM_API_URL}?appid={APP_ID}&currency=1&market_hash_name={urllib.parse.quote(market_hash_name)}"
    )
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[SteamAPI] Request error for '{market_hash_name}': {e}")
        return None

    if not data.get("success"):
        return None

    price_str = data.get("lowest_price") or data.get("median_price")
    if not price_str:
        return None

    s = str(price_str).replace("$", "").replace(",", "").strip()

    try:

        s = s.split()[0]
        return float(s)
    except Exception as e:
        print(f"[SteamAPI] Parse error for '{market_hash_name}' price='{price_str}': {e}")
        return None
