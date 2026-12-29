"""One display session for the local, single-worker ActionOS backend."""
import re
import secrets
from typing import Literal
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

router = APIRouter()
ROOT = Path(__file__).parents[2] / "display"
SCREENS = {
    "home": (0, r"\b(home screen|main screen|go home)\b|முகப்பு"),
    "setup": (94, r"\b(settings|setup|connectors?|mcp)\b|அமைப்புகள்"),
    "history": (3, r"\b(history|recent activity|previous orders?)\b|வரலாறு"),
    "linkedin": (92, r"\blinked\s*in\b|லிங்க்டி|லிங்க்ட்இன்"),
    "maps": (93, r"\b(maps?|directions?|route|navigate|navigation|how to reach|where is|take me to)\b|வழி|வரைபட"),
    "news": (91, r"\b(news|headlines?|briefing)\b|செய்தி"),
    "shopping": (2, r"\b(shopping list|groceries|grocery list)\b|மளிகை"),
    "kitchen": (1, r"\b(cook|cooking|kitchen|recipes?|make|prepare|ingredients)\b|சமையல்|செய்வது"),
    "zomato": (4, r"\b(zomato|order|menu|restaurants?|food|dosa[i]?|biryani|idli|pizza|dinner|lunch|breakfast)\b|\u0921\u094b\u0938\u093e|\u0926\u094b\u0938\u093e|சோமாட்டோ|தோசை|இட்லி|உணவு|பிரியாணி"),
}
current = {"tab": "home", "page": 0, "event": secrets.token_hex(8)}


def current_screen():
    """Use request-local guest state in the public app, device state otherwise."""
    from .guest import active
    guest = active.get()
    return guest.screen if guest else current


def match_tab(text):
    for tab, (page, pattern) in SCREENS.items():
        if re.search(pattern, text, re.I):
            return tab
    return None


def route(text):
    tab = match_tab(text)
    if tab == "maps":
        from .maps import preview
        place = re.sub(r"^.*?\b(?:maps?|directions?|route|navigate|navigation|how to reach|where is|take me to)\b\s*(?:(?:to|for|of)\s+)?", "", text, flags=re.I)
        return preview(place.strip(" ?."))
    return select(tab) if tab else None


class Transcript(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@router.post("/screen")
async def transcript(command: Transcript):
    from .speaker import plan_reply
    if re.search(r"\bpost\b|போஸ்ட்", command.text, re.I):
        from .research import execute
        plan = await plan_reply(command.text, "en-IN")
        if plan.tab in ("linkedin", "edit"):
            state, answer = await execute(plan, command.text)
            await plan.remember(command.text, answer, state)
            return {**(state or current_screen()), "answer": answer}
        return {**current_screen(), "answer": plan.reply}
    if re.search(SCREENS["kitchen"][1], command.text, re.I) and match_tab(command.text) not in ("linkedin", "news"):
        from .kitchen import run
        plan = await plan_reply(command.text, "en-IN")
        if plan.tab == "kitchen":
            state, answer = await run(plan.query, plan.language == "ta-IN")
            await plan.remember(command.text, answer)
            return {**(state or current_screen()), "answer": answer}
        return {**current_screen(), "answer": plan.reply}
    result = route(command.text)
    if not result:
        raise HTTPException(422, "Which screen would you like to open?")
    if result["tab"] == "zomato":
        from .food_panel import lookup
        return await lookup(result["event"], command.text, interpreted=True)
    if result["tab"] in ("news", "linkedin"):
        from .research import run
        plan = await plan_reply(command.text, "en-IN")
        state, answer = await run(result["tab"], plan.query, plan.language == "ta-IN")
        return {**(state or current_screen()), "answer": answer}
    return result


class Dish(BaseModel):
    text: str = Field(min_length=1, max_length=100, pattern=r"\S")
    vegetarian: bool = False


@router.post("/kitchen")
async def kitchen(dish: Dish):
    from .kitchen import run
    state, answer = await run(dish.text)
    return state or dict(current_screen())


class RecipeView(BaseModel):
    event: str
    view: Literal["ingredients", "steps"]


@router.post("/kitchen/view")
async def recipe_view(selection: RecipeView):
    data = current_screen().get("kitchen", {})
    if current_screen()["event"] != selection.event or not data.get("recipe"):
        raise HTTPException(409, "Recipe changed")
    current_screen()["kitchen"] = {**data, "view": selection.view}
    return {"view": selection.view}


@router.post("/menu")
async def menu(dish: Dish):
    from .food_panel import lookup
    ticket = select("zomato")["event"]
    return await lookup(ticket, dish.text.strip(), vegetarian=dish.vegetarian)


@router.get("/screen")
async def screen():
    return dict(current_screen())


@router.get("/panel/")
async def panel():
    return FileResponse(ROOT / "index.html")


@router.get("/panel/{name}")
async def asset(name: str):
    if name not in {"ui.js", "menu.js", "setup.js", "actions.css", "food.js", "food.css", "madurai.webp"}:
        raise HTTPException(404)
    return FileResponse(ROOT / name)



def select(tab, food=None):
    current_screen().pop("maps", None)
    current_screen().pop("research", None)
    current_screen().pop("food", None)
    current_screen().pop("kitchen", None)
    if tab == "zomato":
        current_screen()["food"] = food or {"status":"loading","items":[]}
    current_screen().update(tab=tab, page=SCREENS[tab][0], event=secrets.token_hex(8))
    return dict(current_screen())
