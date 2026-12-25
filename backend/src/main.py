import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .providers import Intent
from .workflow import Request, workflow
from .voice import router as voice_router
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(title="ActionOS", version="0.1")
app.include_router(voice_router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.get("/", include_in_schema=False)
def display():
    return FileResponse(Path(__file__).parents[2] / "ActionOS_Display.html")


@app.get("/health")
def health():
    return {"status": "running", "sarvam_configured": bool(os.getenv("SARVAM_API_KEY")),
            "swiggy_configured": bool(os.getenv("SWIGGY_ACCESS_TOKEN")),
            "zomato_configured": bool(os.getenv("ZOMATO_ACCESS_TOKEN"))}


async def run(state):
    provider = state["request"].provider
    if provider == "swiggy" and not os.getenv("SWIGGY_ACCESS_TOKEN"):
        raise HTTPException(503, "Set SWIGGY_ACCESS_TOKEN in backend/.env")
    if provider == "zomato" and not os.getenv("ZOMATO_ACCESS_TOKEN"):
        raise HTTPException(503, "Set ZOMATO_ACCESS_TOKEN in backend/.env")
    try:
        async with asyncio.timeout(50):
            return (await workflow.ainvoke(state))["screen"]
    except TimeoutError:
        raise HTTPException(504, "Provider timeout") from None
    except Exception:
        raise HTTPException(502, "Provider request failed. Check network and API access.") from None


@app.post("/tasks")
async def task(request: Request):
    """Interpret a transcript with Sarvam, then query Swiggy if a dish is known."""
    if not os.getenv("SARVAM_API_KEY"):
        raise HTTPException(503, "Set SARVAM_API_KEY in backend/.env")
    return await run({"request": request})


@app.post("/food/search")
async def direct(request: Request):
    """Search the selected MCP server using a dish name in text."""
    if len(request.text) > 100:
        raise HTTPException(422, "Use a dish name up to 100 characters")
    return await run({"request": request, "intent": Intent(query=request.text.strip(),
                                                          vegetarian=request.vegetarian)})
