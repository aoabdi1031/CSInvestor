import threading
import time
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from pathlib import Path
import database
import steam_api
import json
import re
import urllib.parse
from typing import Optional
import requests

WEARS = [
    "Factory New",
    "Minimal Wear",
    "Field-Tested",
    "Well-Worn",
    "Battle-Scarred"
]

SKINS_FILE = Path("cs2_skin_names.json")
3
def load_skins():
    if SKINS_FILE.exists():
        with open(SKINS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                return data.get("skins", [])
    return []


class Item(BaseModel):
    name: str
    wear: str


app = FastAPI()

# initialize DB
database.initialize_db()


# Background price updater 
def poll_prices():
    while True:
        rows = database.get_items_for_polling() 
        for item_id, name, wear in rows:
            try:
                new_price = steam_api.get_price_from_steam(name, wear)
                if new_price is None:
                    print(f"⚠️ No new price for {name} ({wear}), skipping")
                    continue
                database.update_item_price_by_id(item_id, new_price)
                print(f"[{time.strftime('%X')}] Updated id={item_id} {name} ({wear}): {new_price}")
            except Exception as e:
                print(f"Error polling {name} ({wear}): {e}")
        time.sleep(600)  


threading.Thread(target=poll_prices, daemon=True).start()


# --- Endpoints ---

@app.get("/skins/")
def get_skins():
    skins = load_skins()
    return {"skins": skins}


@app.get("/wears/")
def get_wears():
    return {"wears": WEARS}


@app.get("/items/")
def list_items():
    rows = database.get_all_items() 
    out = []
    for item in rows:
        item_id = item["id"]
        name = item["name"]
        wear = item["wear"]
        price = item["price"]
        icon_url = item["icon_url"]

        base_price = database.get_price_24h_ago(item_id)
        if base_price is None:
            base_price = database.get_previous_price(item_id)

        change_24h = 0.0
        try:
            if base_price is not None and base_price > 0 and price is not None:
                change_24h = round(((price - base_price) / base_price) * 100, 2)
        except Exception:
            pass

        out.append({
            "id": item_id,
            "name": name,
            "wear": wear,
            "price": price,
            "icon_url": icon_url,
            "change_24h": change_24h
        })
    return {"items": out}


@app.post("/add-item/")
def add_item(item: Item):
    """Add item with wear. Will fetch price and icon URL from Steam."""
    price = steam_api.get_price_from_steam(item.name, item.wear)
    if price is None:
        raise HTTPException(status_code=400, detail=f"Could not fetch price for {item.name} ({item.wear})")

    icon_url = fetch_icon_url(f"{item.name} ({item.wear})")

    database.add_item(item.name, item.wear, price, icon_url or "")

    return {
        "success": True,
        "message": f"Added {item.name} ({item.wear})",
        "price": price,
        "icon_url": icon_url
    }


@app.delete("/remove-item/{item_id}")
def remove_item_endpoint(item_id: int):
    deleted = database.remove_item(item_id)
    if deleted:
        return {"success": True, "removed": item_id}
    raise HTTPException(status_code=404, detail="Item not found")


@app.get("/price-history/")
def price_history(item_id: int = Query(...)):
    """Return price history for item identified by id."""
    history = database.get_price_history_by_id(item_id)
    return {"item_id": item_id, "history": [{"price": p, "timestamp": ts} for p, ts in history]}


@app.get("/price/")
def get_price_from_steam(itemname: str, wear: str = Query(None), currency: int = 1):
    """
    If wear is provided use both; else try to fetch with just the name.
    (This endpoint mainly preserved for compatibility with the Android fetchPrice usage.)
    """
    if wear:
        price = steam_api.get_price_from_steam(itemname, wear)
    else:
        price = steam_api.get_price_from_steam(itemname, "Factory New") 
    if price is None:
        return {"success": False, "message": "Unable to fetch price"}
    return {"success": True, "lowest_price": f"${price:.2f}"}


@app.get("/icon/")
def fetch_icon_url(market_name: str) -> str | None:
    page_url = "https://steamcommunity.com/market/listings/730/" + urllib.parse.quote(market_name)
    r = requests.get(page_url, timeout=10)
    r.raise_for_status()
    html = r.text

    m = re.search(r'"icon_url"\s*:\s*"([^"]+)"', html)
    if not m:
        m = re.search(r"icon_url'\s*:\s*'([^']+)'", html)
    if not m:
        print(f"[ICON_URL] No match found for {market_name}")
        return None

    icon_token = m.group(1).replace("\\/", "/").replace("\\\\", "\\")
    full_url = f"https://steamcommunity-a.akamaihd.net/economy/image/{icon_token}"

    # 🔹 Debug print
    print(f"[ICON_URL] {market_name} → {full_url}")

    return full_url


@app.post("/update-icons/")
def update_icons():
    items = database.get_all_items()  
    updated = []
    for item in items:
        if not item["icon_url"]:  
            new_url = fetch_icon_url(f"{item['name']} ({item['wear']})")
            if new_url:
                database.update_icon_url(item["id"], new_url)
                updated.append({"id": item["id"], "name": item["name"], "icon_url": new_url})
    return {"updated": updated}

