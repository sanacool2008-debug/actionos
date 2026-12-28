"""Read-only dish search. Only public menu fields reach the display."""
import asyncio
import json
import re
from decimal import Decimal, InvalidOperation

from . import panel, providers
from .vault import credential
from .workflow import Request, workflow


def dish_terms(text):
    aliases = {"biriyani": "biryani", "briyani": "biryani", "biriani": "biryani",
               "biryanis": "biryani", "chkn": "chicken", "dosai": "dosa"}
    return {aliases.get(word, word) for word in re.findall(r"[a-z]+", text.casefold())}


def choices(data, query=""):
    # Restaurant search can include unrelated dishes from the same kitchen.
    required = dish_terms(query) & {"mutton", "chicken", "fish", "prawn", "paneer", "biryani"}

    if isinstance(data, list):
        for block in data:
            if isinstance(block, str):
                try:
                    block = json.loads(block)
                except ValueError:
                    continue
            if isinstance(block, dict) and "results" in block:
                return choices(block, query)
        return []
    if not isinstance(data, dict):
        return []
    result, seen = [], set()
    for restaurant in data.get("results") or []:
        if not isinstance(restaurant, dict):
            continue
        store = str(restaurant.get("name") or "").strip()
        rating = str(restaurant.get("rating") or "").strip()
        if not re.fullmatch(r"[0-5](?:\.[0-9]+)?", rating) or not 0 < float(rating) <= 5:
            rating = None
        else:
            rating = f"{float(rating):.1f}"
        for item in restaurant.get("items") or []:
            if not isinstance(item, dict):
                continue
            dish = str(item.get("name") or "").strip()
            if not required.issubset(dish_terms(dish)):
                continue
            try:
                price = Decimal(str(item["price"]))
                if not price.is_finite() or not 0 < price < 100000:
                    continue
                paise = int((price * 100).to_integral_value())
            except (KeyError, InvalidOperation, ValueError):
                continue
            key = (store, dish, paise)
            if store and dish and paise and key not in seen:
                seen.add(key)
                result.append(dict(dish=dish[:100], store=store[:100], paise=paise, rating=rating,
                                   eta=str(restaurant.get("eta") or "ETA unavailable")[:32]))
                if len(result) == 20:
                    return result
    return result


def finish(ticket, screen=None, error=None, max_price=None):
    if panel.current["event"] != ticket:
        return None
    items = choices(screen.get("results"), screen.get("query") or "") if screen else []
    if max_price:
        items = [item for item in items if item["paise"] <= max_price * 100]
    return panel.select("zomato", food={"query": (screen or {}).get("query", ""),
                        "items": items, "status": error or ("ready" if items else "empty")})


async def lookup(ticket, text, interpreted=False, vegetarian=False, max_price=None):
    if not credential("ZOMATO_ACCESS_TOKEN"):
        return finish(ticket, error="token")
    try:
        state = {"request": Request(text=text, provider="zomato", vegetarian=vegetarian)}
        if not interpreted:
            state["intent"] = providers.Intent(query=text, vegetarian=vegetarian)
        result = await asyncio.wait_for(workflow.ainvoke(state), 35)
        return finish(ticket, result["screen"], max_price=max_price)
    except Exception:
        return finish(ticket, error="unavailable")
