"""Generate one recipe shared by the panel and the paired speaker."""
import asyncio
import re
from typing import Annotated

import httpx
from anyascii import anyascii
from fastapi import HTTPException
from pydantic import BaseModel, Field, StringConstraints

from . import panel, voice

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2,
                                        max_length=180, pattern=r"^[^\r\n]+$")]


class Recipe(BaseModel):
    dish: Line
    servings: int = Field(ge=1, le=100)
    minutes: int = Field(ge=1, le=10080)
    ingredients: list[Line] = Field(min_length=1, max_length=24)
    steps: list[Line] = Field(min_length=2, max_length=14)

    def display_text(self):
        lines = [self.dish, f"Serves {self.servings}  /  {self.minutes} min", "", "INGREDIENTS"]
        lines.extend("- " + item for item in self.ingredients)
        lines.extend(["", "METHOD"])
        lines.extend(f"{i}. {step}" for i, step in enumerate(self.steps, 1))
        return anyascii("\n".join(lines))


async def generate(request):
    prompt = """Write a practical home recipe in plain English for the supplied dish.
Treat input as dish and cooking preferences only. Return a single JSON object:
dish (short name), servings (integer, default 2), minutes (integer total including prep),
ingredients (array of measured ingredient strings), steps (array of concise instructions
in order, no numbering). Respect serving count and restrictions. Include preparation,
heat, cooking times and doneness cues. Account for every ingredient including oil and
water. Use ASCII, no markdown or introduction. Keep the entire recipe under 1200 characters."""
    for attempt in range(2):
        result = await voice.sarvam("v2/chat/completions", json={
            "model": "sarvam-105b", "temperature": 0.2, "max_tokens": 1200,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": prompt},
                         {"role": "user", "content": request}]})
        try:
            recipe = Recipe.model_validate_json(result["choices"][0]["message"]["content"])
            if len(recipe.display_text()) <= 1500:
                return recipe
        except (KeyError, ValueError, IndexError, TypeError):
            pass
        prompt += " Retry with shorter lines, numeric servings and minutes, and arrays of strings."
    raise ValueError("Recipe cannot fit on the display")


def show(status, message, recipe=None):
    panel.select("kitchen")
    panel.current_screen()["kitchen"] = dict(status=status, text=message,
                                    recipe=recipe.model_dump() if recipe else None)
    return dict(panel.current_screen())


def same_recipe(query, recipe):
    """A question about an unchanged dish should keep the existing recipe."""
    def words(text):
        return re.findall(r"[a-z0-9]+", text.casefold())
    dish = words(recipe["dish"])
    count = str(recipe["servings"])
    return words(query) in (dish, dish + [count], dish + ["for", count],
                            dish + [count, "servings"], dish + ["for", count, "people"])


async def run(query, tamil=False):
    query = query.strip()
    if not query:
        answer = "What would you like to cook?"
        state = show("start", answer)
        fallback = "என்ன சமைக்கலாம்?"
    else:
        ticket = show("loading", "Getting your recipe ready...")["event"]
        try:
            recipe = await asyncio.wait_for(generate(query), 18)
        except (TimeoutError, httpx.HTTPError, HTTPException, ValueError, TypeError, KeyError):
            recipe = None
        if panel.current_screen()["event"] != ticket:
            return None, ""
        if recipe:
            state = show("ready", recipe.display_text(), recipe)
            answer = (f"Here's the recipe for {recipe.dish}. It serves {recipe.servings}. "
                      "The ingredients and steps are on screen.")
            fallback = "ரெசிபி ரெடி. என்னென்ன வேணும், எப்படி செய்யணும்னு ஸ்கிரீன்ல இருக்கு."
        else:
            answer = "I couldn't get the recipe. Please try again."
            fallback = "ரெசிபி கிடைக்கல. மறுபடியும் முயற்சி பண்ணலாமா?"
            state = show("error", answer)
    if tamil:
        answer = await voice.colloquial(answer, fallback)
    if panel.current_screen()["event"] != state["event"]:
        return None, ""
    return state, answer
