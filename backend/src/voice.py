from . import panel
from .providers import Intent
from .food_panel import finish
from .vault import credential
import asyncio
import json
import re
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from .workflow import Request as Search, workflow

router = APIRouter()

SPOKEN_STYLE = """Speak like a friend chatting in person. Use short, relaxed sentences.
Match their mood. In English use contractions and everyday words. In Tamil, use casual
spoken Tamil from Tamil Nadu, including natural English loanwords in Tamil script.
பேசுற மாதிரி பதில் சொல்லு. 'வேண்டுமா'க்கு பதிலா 'வேணுமா', 'இருக்கிறது'க்கு
பதிலா 'இருக்கு', 'செய்யலாம்'க்கு பதிலா 'பண்ணலாம்' மாதிரி பேசு.
Keep it warm and respectful. Skip formal greetings, scripted acknowledgments,
forced slang, pet names and unnecessary follow-up questions. Apply this to speech only."""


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


async def colloquial(english, fallback):
    """Translate only the spoken line. Preserve the original on errors or altered numbers."""
    if not english.strip() or len(english) > 1000:
        return fallback
    try:
        result = await asyncio.wait_for(sarvam("translate", json={
            "model": "mayura:v1", "input": english, "mode": "modern-colloquial",
            "source_language_code": "en-IN", "target_language_code": "ta-IN",
            "speaker_gender": "Female", "numerals_format": "international"}), 4)
        translated = result["translated_text"].strip()
        numbers = r"\d+(?:\.\d+)?"
        if (re.search(r"[஀-௿]", translated) and len(translated) <= 500
                and sorted(re.findall(numbers, translated)) == sorted(re.findall(numbers, english))):
            return translated
    except (TimeoutError, httpx.HTTPError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        pass
    return fallback


async def speak(text, language, pace=1):
    result = await sarvam("text-to-speech", json={
        "text": text, "target_language_code": language, "model": "bulbul:v4-flash",
        "speaker": "aparna_en_companion", "pace": pace,
        "speech_sample_rate": 16000, "output_audio_codec": "wav"})
    return result["audios"][0]


def reply(screen, tamil):
    if screen["type"] == "clarification":
        return "என்ன சாப்பிடலாம்?" if tamil else screen["message"]
    data = screen["results"]
    if screen.get("provider") == "zomato":
        restaurants = data.get("results", []) if isinstance(data, dict) else []
        if not restaurants:
            return ("பக்கத்துல எங்கேயும் கிடைக்கல. வேற ஏதாவது பாக்கலாமா?" if tamil
                    else "No nearby restaurants found for that dish.")
        best = restaurants[0]
        name = str(best.get("name", "")).strip()
        rating = best.get("rating")
        eta = str(best.get("eta", "")).strip()
        query = screen.get("query") or "that dish"
        if tamil:
            count = f"{query}க்கு {len(restaurants)} இடம் கிடைச்சிருக்கு."
            details = f" {name}ல கிடைக்குது" if name else ""
            if rating:
                details += f", ரேட்டிங் {rating}"
            if eta:
                span = re.sub(r"\s*[–-]\s*", " முதல் ", eta).replace("mins", "நிமிடம்")
                details += f". டெலிவரிக்கு {span} ஆகும்"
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
        return "இந்த டிஷ் சாம்பிள் மெனுல இல்ல." if tamil else "That dish isn't on the sample menu."
    dish = items[0]
    price = int(dish["price_inr"])
    name = dish["name"]
    if tamil:
        label = "மசாலா தோசை" if name == "Masala Dosa" else name
        return f"{label} விலை {price} ரூபாய்."
    return f"{name} costs {price} rupees at {data['restaurant']}."


@router.post("/voice")
async def listen(request: Request, provider: Literal["demo", "zomato"] = "zomato", destination: bool = False):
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
        if destination:
            from .guest import active
            if active.get():
                return {"transcript": transcript, "language": speech.get("language_code")}
            return {"transcript": transcript}
        language = speech.get("language_code") or "unknown"
        heard = perf_counter()
        from .speaker import plan_reply
        from .research import execute
        stage = "Conversation"
        plan = await plan_reply(transcript, language)
        lang = plan.language
        query = plan.query.strip()
        if plan.tab != "zomato" or not query:
            target = None
            answer = plan.reply
            if plan.tab == "kitchen":
                from .kitchen import run
                stage = "Recipe"
                target, answer = await run(query, lang == "ta-IN")
                if not target:
                    raise HTTPException(409, "Recipe request replaced")
            elif plan.tab in ("news", "linkedin", "edit", "knowledge"):
                stage = "Research"
                target, answer = await execute(plan, transcript)
            elif plan.tab == "maps":
                from .maps import preview
                target = preview(query)
            elif plan.tab in panel.SCREENS:
                target = panel.select(plan.tab, food={"status": "start", "items": []})
            await plan.remember(transcript, answer, target)
            found = perf_counter()
            stage = "Speech synthesis"
            output = await speak(answer, lang)
            return dict(transcript=transcript, language=language, reply_language=lang, query=query, answer=answer,
                        audio=output, screen=target, seconds=[round(heard-start,2),round(found-heard,2),round(perf_counter()-found,2)])
        target = panel.select("zomato")
        if provider == "zomato" and not credential("ZOMATO_ACCESS_TOKEN"):
            finish(target["event"], error="token")
            raise HTTPException(503, "Set ZOMATO_ACCESS_TOKEN in backend/.env")
        stage = "Search"
        kwargs = dict(text=query, provider=provider, vegetarian=plan.vegetarian)
        if provider != "zomato":
            kwargs.update(latitude=0, longitude=0)
        try:
            screen = (await asyncio.wait_for(workflow.ainvoke({"request": Search(**kwargs), "intent": Intent(query=query, vegetarian=plan.vegetarian)}), 45))["screen"]
        except Exception:
            finish(target["event"], error="unavailable")
            raise
        target = finish(target["event"], screen, error=None if provider == "zomato" else "demo",
                        max_price=plan.max_price)
        if plan.max_price and provider == "zomato":
            items = target["food"]["items"] if target else []
            answer = (f"இந்த பட்ஜெட்டுல {len(items)} ஆப்ஷன் கிடைச்சிருக்கு." if lang == "ta-IN"
                      else f"Found {len(items)} options at or below {plan.max_price} rupees.")
        else:
            answer = reply(screen, lang == "ta-IN")
        if lang == "ta-IN":
            english = (f"Found {len(items)} options at or below {plan.max_price} rupees."
                       if plan.max_price and provider == "zomato" else reply(screen, False))
            answer = await colloquial(english, answer)
        await plan.remember(transcript, answer)
        found = perf_counter()
        stage = "Speech synthesis"
        output = await speak(answer, lang)
        return dict(transcript=transcript, language=language, reply_language=lang, query=screen.get("query"), answer=answer, audio=output, screen=target,
                    seconds=[round(t, 2) for t in (heard-start, found-heard, perf_counter()-found)])
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"{stage} failed (HTTP {exc.response.status_code})") from None
    except Exception:
        raise HTTPException(502, f"{stage} failed. Please retry.") from None
