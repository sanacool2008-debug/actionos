"""Run python -m backend.prepare_replies to refresh local Aparna recovery audio."""
import asyncio
import json

from .src import vault, voice
from .src.speaker import pcm_wav


async def prepare(language):
    response = await voice.sarvam("v2/chat/completions", json={
        "model": "sarvam-105b", "max_tokens": 480,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content":
            "Write four warm, informal voice assistant updates, 4-7 words each in "
            + ("spoken Tamil using Tamil script" if language == "ta-IN" else "English")
            + ". Return JSON strings keyed by: unavailable (Zomato is temporarily offline, retry later; "
              "mention Zomato, NEVER say no results or no food), "
              "empty (no matches, suggest another dish), checking (search ongoing, watch screen), "
              "retry (couldn't respond, please repeat). No emoji or labels. "
              'Use flat JSON {"unavailable":"...","empty":"...","checking":"...","retry":"..."}'}]})
    lines = json.loads(response["choices"][0]["message"]["content"])
    for key in ("unavailable", "empty", "checking", "retry"):
        if not isinstance(lines[key], str):
            raise ValueError(lines)
        audio = await voice.speak(lines[key], language)
        size = len(pcm_wav(audio)) - 44
        if not 0 < size <= 192000:
            raise ValueError("Reply outside playback limits")
        print(language, key, lines[key], round(size / 32000, 2), flush=True)
        path = vault.ROOT / f"aparna-{language}-{key}.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(spoken_response=lines[key], audio_base64=audio)))
        temp.replace(path)


async def prepare_offline():
    vault.ROOT.mkdir(exist_ok=True)
    line = "Voice service unavailable. Please try again."
    audio = await voice.speak(line, "en-IN")
    if not 0 < len(pcm_wav(audio)) - 44 <= 192000:
        raise ValueError("Reply outside playback limits")
    path = vault.ROOT / "aparna-en-IN-offline.json"
    path.write_text(json.dumps(dict(spoken_response=line, audio_base64=audio)), encoding="utf-8")


async def main():
    vault.ROOT.mkdir(exist_ok=True)
    await asyncio.gather(prepare("ta-IN"), prepare("en-IN"), prepare_offline())


if __name__ == "__main__":
    asyncio.run(main())
