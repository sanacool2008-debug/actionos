"""Run with python -m backend.smoke_voice. Uses live Sarvam credits and offline food data."""
import asyncio
import base64
import subprocess
import sys
import httpx
from backend.src.main import app
from backend.src.voice import speak


async def test():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        for lang, text in [("en-IN", "I would like a masala dosa please."),
                           ("ta-IN", "எனக்கு மசாலா தோசை வேண்டும்.")]:
            audio = base64.b64decode(await speak(text, lang))
            mime = "audio/wav"
            if "--webm" in sys.argv:
                audio = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0",
                                        "-c:a", "libopus", "-f", "webm", "pipe:1"],
                                       input=audio, capture_output=True, check=True).stdout
                mime = "audio/webm"
            r = await client.post("/voice?provider=demo", content=audio, headers={"Content-Type": mime})
            if r.is_error:
                raise RuntimeError(r.json()["detail"])
            data = r.json()
            sound = base64.b64decode(data.pop("audio"))
            print(data, len(sound))
            assert sound.startswith(b"RIFF") and "94" in data["answer"] and data["language"] == lang


if __name__ == "__main__":
    asyncio.run(test())
