"""Public, single-worker Render demo. Never mount the device routers here."""
import os
import secrets
import tempfile
import time
from collections import deque
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import kitchen, maps, memory, panel, research, speaker, voice
from .guest import Guest, active

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
storage = tempfile.TemporaryDirectory(prefix="actionos-guests-")
visitors = {}
usage = deque()
TTL = 1800
LIMIT = int(os.getenv("DEMO_ACTION_LIMIT", "10"))
HOURLY = int(os.getenv("DEMO_HOURLY_LIMIT", "100"))
PAID = {"/voice", "/ask", "/maps", "/maps/spots", "/kitchen"}
COOKIE = "actionos_guest"


def expire():
    now = time.monotonic()
    for key, guest in list(visitors.items()):
        if not guest.busy and now - guest.created >= TTL:
            del visitors[key]
            guest.database.unlink(missing_ok=True)
    while usage and now - usage[0] >= 3600:
        usage.popleft()


@app.middleware("http")
async def session(request: Request, call_next):
    path = request.url.path
    if path in ("/", "/health") or (path.startswith("/panel/") and path != "/panel/"):
        return await call_next(request)
    expire()
    key = request.cookies.get(COOKIE)
    guest = visitors.get(key)
    fresh = guest is None
    if fresh:
        if path != "/panel/" or request.method != "GET":
            return JSONResponse({"detail": "Session expired. Reload the demo."}, 401)
        if len(visitors) >= 150:
            return JSONResponse({"detail": "Demo full. Try again later."}, 503)
        key = secrets.token_urlsafe(32)
        guest = visitors[key] = Guest(Path(storage.name) / (secrets.token_hex(16) + ".db"))
    writing = request.method == "POST"
    if writing:
        if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
            return JSONResponse({"detail": "Use the demo page."}, 403)
        if guest.busy:
            return JSONResponse({"detail": "Wait for your current request."}, 409)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 8 or int(size) > (2_000_000 if path == "/voice" else 4096):
            return JSONResponse({"detail": "Invalid request size."}, 413)
        if path in PAID:
            if guest.requests >= LIMIT or len(usage) >= HOURLY:
                return JSONResponse({"detail": "Demo usage limit reached. Please try later."}, 429)
            guest.requests += 1
            usage.append(time.monotonic())
        guest.busy = True
    token = active.set(guest)
    try:
        try:
            response = await call_next(request)
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, IndexError):
            response = JSONResponse({"detail": "The demo service couldn't complete that request. Try again."}, 502)
        if fresh:
            response.set_cookie(COOKIE, key, max_age=TTL, httponly=True, samesite="strict",
                                secure=bool(os.getenv("RENDER")) or request.url.scheme == "https")
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Demo-Remaining"] = str(max(0, LIMIT - guest.requests))
        return response
    finally:
        active.reset(token)
        if writing:
            guest.busy = False


@app.get("/")
async def root():
    return RedirectResponse("/panel/")


@app.get("/health")
async def health():
    expire()
    return {"status": "running"}


@app.get("/panel/")
async def home():
    page = (panel.ROOT / "index.html").read_text("utf8")
    return HTMLResponse(page.replace('<script src="setup.js"></script>',
                                     '<script src="demo.js"></script>'))


@app.get("/panel/{name}")
async def asset(name: str):
    if name in {"demo.js", "demo.css"}:
        return FileResponse(panel.ROOT / name)
    if name == "setup.js":
        raise HTTPException(404)
    return await panel.asset(name)


app.get("/screen")(panel.screen)
app.post("/kitchen")(panel.kitchen)
app.post("/kitchen/view")(panel.recipe_view)
app.post("/maps")(maps.go)
app.post("/maps/spots")(maps.spot_action)
app.get("/maps/{event}.jpg")(maps.picture)


class Edit(BaseModel):
    event: str
    text: str = Field(min_length=1, max_length=1500, pattern=r"\S")


@app.post("/draft")
async def edit(change: Edit):
    state = panel.current_screen()
    draft = state.get("research", {})
    if state["event"] != change.event or state["tab"] != "linkedin" or draft.get("status") != "draft":
        raise HTTPException(409, "Draft no longer active")
    version, context = memory.load()
    updated = research.update("linkedin", "draft", change.text.strip(), draft.get("sources"))
    plan = speaker.VoicePlan(tab="edit", reply="Draft saved.", language=context.get("last_language") or "en-IN")
    plan._version, plan._active = version, context.get("active")
    await plan.remember("Edited the draft on screen", plan.reply, updated)
    return updated


@app.post("/linkedin/decision")
async def simulate(choice: research.Decision):
    state = panel.current_screen()
    draft = state.get("research", {})
    if state["event"] != choice.event or state["tab"] != "linkedin" or draft.get("status") != "draft":
        raise HTTPException(409, "Draft no longer active")
    if choice.action == "discard":
        return panel.select("home")
    if choice.action != "approve":
        raise HTTPException(422, "Unknown action")
    return research.update("linkedin", "simulated", "Demo complete. Nothing was posted to LinkedIn.")


MENU = [
    ("Masala Dosa", "Temple Tiffins", 95, 4.6), ("Idli", "Morning Kitchen", 50, 4.5),
    ("Ghee Pongal", "Temple Tiffins", 85, 4.3), ("Veg Biryani", "Spice House", 160, 4.7),
    ("Paneer Pizza", "Oven Corner", 220, 4.4), ("Rava Dosa", "Morning Kitchen", 80, 4.2),
    ("Lemon Rice", "Spice House", 75, 4.6), ("Cheese Pizza", "Oven Corner", 180, 4.5),
]


def sample(query, budget=None):
    words = set(query.casefold().split())
    items = [dict(dish=dish, store=store, paise=price*100, rating=rating, eta="20–30 min")
             for dish, store, price, rating in MENU
             if (not words or words.intersection(dish.casefold().split())) and
             (budget is None or price <= budget)]
    return panel.select("zomato", dict(status="ready" if items else "empty", items=items,
                                      query=query, simulated=True))


@app.post("/menu")
async def menu(dish: panel.Dish):
    return sample(dish.text)


class Command(BaseModel):
    text: str = Field(min_length=1, max_length=500, pattern=r"\S")


async def respond(text, hint=None, speak=False):
    if not os.getenv("DEMO_SARVAM_API_KEY"):
        raise HTTPException(503, "The AI demo is not configured yet. Try the sample Zomato menu.")
    plan = await speaker.plan_reply(text, hint)
    tamil = plan.language == "ta-IN"
    state, answer = None, plan.reply
    if plan.tab == "zomato":
        state = sample(plan.query, plan.max_price)
        if state["food"]["items"]:
            answer = "மாதிரி மெனுவைப் பாருங்க." if tamil else "Here are your sample menu options."
        else:
            answer = "மாதிரி மெனுவில் கிடைக்கவில்லை." if tamil else "Try another dish from the sample menu."
    elif plan.tab in ("news", "linkedin", "edit", "knowledge"):
        state, answer = await research.execute(plan, text)
    elif plan.tab == "kitchen":
        state, answer = await kitchen.run(plan.query, tamil)
    elif plan.tab == "maps":
        state = maps.preview(plan.query)
    elif plan.tab == "home":
        state = panel.select("home")
    elif plan.tab not in ("chat", "unknown"):
        answer = "That device feature isn't available in this demo."
    await plan.remember(text, answer, state)
    audio = None
    if speak and answer:
        try:
            audio = await voice.speak(answer, plan.language)
        except (httpx.HTTPError, HTTPException, KeyError, ValueError, IndexError, TimeoutError):
            pass  # Keep the transcript and result when speech synthesis is unavailable.
    return dict(transcript=text, answer=answer, reply_language=plan.language, audio=audio)


@app.post("/ask")
async def ask(command: Command):
    return await respond(command.text.strip())


@app.post("/voice")
async def listen(request: Request, destination: bool = False):
    speech = await voice.listen(request, provider="demo", destination=True)
    if destination:
        return speech
    return await respond(speech["transcript"][:500], speech.get("language"), speak=True)
