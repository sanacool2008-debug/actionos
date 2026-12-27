from .panel import route
from .food_panel import finish
from .vault import credential
import asyncio
import json
import os
import re
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from .workflow import Request as Search, workflow

router = APIRouter()


@router.get("/voice", include_in_schema=False)
def lab():
    return FileResponse(Path(__file__).with_name("voice.html"))


async def sarvam(endpoint, **kwargs):
    key = credential("SARVAM_API_KEY")
    if not key:
        raise HTTPException(503, "Sarvam key missing")
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post("https://api.sarvam.ai/" + endpoint,
                                     headers={"api-subscription-key": key}, **kwargs)
        response.raise_for_status()
        return response.json()


async def speak(text, language, pace=1):
    result = await sarvam("text-to-speech", json={
        "text": text, "target_language_code": language, "model": "bulbul:v4-flash",
        "speaker": "aparna_en_companion", "pace": pace,
        "speech_sample_rate": 16000, "output_audio_codec": "wav"})
    return result["audios"][0]


def reply(screen, tamil):
    if screen["type"] == "clarification":
        return "என்ன உணவு வேண்டும்?" if tamil else screen["message"]
    data = screen["results"]
    if screen.get("provider") == "zomato":
        restaurants = data.get("results", []) if isinstance(data, dict) else []
        if not restaurants:
            return ("அருகில் உணவகங்கள் எதுவும் கிடைக்கவில்லை." if tamil
                    else "No nearby restaurants found for that dish.")
        best = restaurants[0]
        name = str(best.get("name", "")).strip()
        rating = best.get("rating")
        eta = str(best.get("eta", "")).strip()
        query = screen.get("query") or "that dish"
        if tamil:
            count = f"{query}க்கு {len(restaurants)} உணவகங்கள் கிடைத்தன."
            details = f" சிறந்த பொருத்தம் {name}" if name else ""
            if rating:
                details += f", மதிப்பீடு {rating}"
            if eta:
                span = re.sub(r"\s*[–-]\s*", " முதல் ", eta).replace("mins", "நிமிடம்")
                details += f". விநியோக நேரம் {span}"
            return count + details + "."
        details = f" Top match: {name}" if name else ""
        if rating:
            details += f", rated {rating}"
        if eta:
            span = re.sub(r"\s*[–-]\s*", " to ", eta).replace("mins", "minutes")
            details += f", delivery in {span}"
        return f"Found {len(restaurants)} restaurants for {query}.{details}."
    if isinstance(data, list):
        data = json.loads(data[0])
    items = data["items"]
    if not items:
        return "இந்த உணவு மாதிரி பட்டியலில் இல்லை." if tamil else "That dish isn't on the sample menu."
    dish = items[0]
    price = int(dish["price_inr"])
    name = dish["name"]
    if tamil:
        label = "மசாலா தோசை" if name == "Masala Dosa" else name
        return f"{label} விலை {price} ரூபாய்."
    return f"{name} costs {price} rupees at {data['restaurant']}."


@router.post("/voice")
async def listen(request: Request, provider: Literal["demo", "zomato"] = "zomato"):
    """Transcribe speech, search the chosen provider, speak the answer."""
    mime = request.headers.get("content-type", "").split(";")[0]
    if mime not in ("audio/wav", "audio/webm"):
        raise HTTPException(415, "Use WAV or WebM audio")
    audio = bytearray()
    async for chunk in request.stream():
        audio.extend(chunk)
        if len(audio) > 2_000_000:
            raise HTTPException(413, "Recording too large")
    if len(audio) < 100:
        raise HTTPException(400, "Empty recording")
    stage = "Transcription"
    start = perf_counter()
    try:
        speech = await sarvam("speech-to-text", data={"model": "saaras:v3", "language_code": "unknown"},
                              files={"file": ("clip." + mime.split("/")[1], bytes(audio), mime)})
        transcript = speech["transcript"].strip()
        if not transcript:
            raise HTTPException(422, "No speech detected. Please try again.")
        language = speech.get("language_code") or "unknown"
        heard = perf_counter()
        target = route(transcript)
        if target and target["tab"] in ("news", "linkedin"):
            from .speaker import plan_reply
            from .research import run
            stage = "Research"
            plan = await plan_reply(transcript, language)
            state, answer = await run(target["tab"], plan.query, plan.language == "ta-IN")
            found = perf_counter()
            lang = plan.language if state and state["research"]["status"] in ("draft", "ready") else "en-IN"
            output = await speak(answer, lang)
            return dict(transcript=transcript, language=language, query=plan.query, answer=answer,
                        audio=output, screen=state, seconds=[round(heard-start,2),round(found-heard,2),round(perf_counter()-found,2)])
        if target and target["tab"] != "zomato":
            answer = "Opening " + target["tab"]
            output = await speak(answer, "en-IN")
            return dict(transcript=transcript, language=language, query=None, audio=output,
                        answer=answer, screen=target, seconds=[round(heard-start, 2), 0, 0])
        if provider == "zomato" and not credential("ZOMATO_ACCESS_TOKEN"):
            if target:
                finish(target["event"], error="token")
            raise HTTPException(503, "Set ZOMATO_ACCESS_TOKEN in backend/.env")
        if not target:
            target = route("zomato")
        stage = "Search"
        normalized = re.sub(r"மசாலா\s*தோசை", "Masala Dosa", transcript)
        kwargs = dict(text=normalized, provider=provider)
        if provider != "zomato":
            kwargs.update(latitude=0, longitude=0)
        try:
            screen = (await asyncio.wait_for(workflow.ainvoke({"request": Search(**kwargs)}), 45))["screen"]
        except Exception:
            finish(target["event"], error="unavailable")
            raise
        target = finish(target["event"], screen, error=None if provider == "zomato" else "demo")
        answer = reply(screen, language == "ta-IN")
        found = perf_counter()
        stage = "Speech synthesis"
        output = await speak(answer, "ta-IN" if language == "ta-IN" else "en-IN")
        return dict(transcript=transcript, language=language, query=screen.get("query"), answer=answer, audio=output, screen=target,
                    seconds=[round(t, 2) for t in (heard-start, found-heard, perf_counter()-found)])
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"{stage} failed (HTTP {exc.response.status_code})") from None
    except Exception:
        raise HTTPException(502, f"{stage} failed. Please retry.") from None
