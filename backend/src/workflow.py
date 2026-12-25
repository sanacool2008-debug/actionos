import re
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field, model_validator

from . import providers


class Request(BaseModel):
    provider: Literal["demo", "swiggy", "zomato"] = "demo"
    text: str = Field(min_length=1, max_length=500, pattern=r"\S")
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    address_id: str | None = Field(None, pattern=r"^[0-9]{1,32}$", coerce_numbers_to_str=True)
    vegetarian: bool = False

    @model_validator(mode="after")
    def validate_location(self):
        if self.provider != "zomato" and (self.latitude is None or self.longitude is None):
            raise ValueError("Latitude and longitude required for this provider")
        return self


class State(TypedDict, total=False):
    request: Request
    intent: providers.Intent
    screen: dict


async def understand(state: State):
    request = state["request"]
    intent = await providers.interpret(request.text)
    intent.vegetarian |= request.vegetarian
    return {"intent": intent}


async def search(state: State):
    request = state["request"]
    intent = state["intent"]
    query = re.sub(r"\bdosai\b", "Dosa", intent.query, flags=re.IGNORECASE)
    intent = intent.model_copy(update={"query": query})
    provider = getattr(providers, request.provider)
    if request.provider == "zomato":
        results = await provider(intent, address_id=request.address_id)
    else:
        results = await provider(intent, request.latitude, request.longitude)
    return {"screen": {"tab": "Main", "type": "food_options", "provider": request.provider,
                       "query": intent.query, "results": results}}


def clarify(state: State):
    return {"screen": {"tab": "Main", "type": "clarification",
                       "message": "Which dish or cuisine would you like?"}}


builder = StateGraph(State)
builder.add_node("understand", understand)
builder.add_node("search", search)
builder.add_node("clarify", clarify)
builder.add_conditional_edges(START, lambda s: "search" if "intent" in s else "understand")
builder.add_conditional_edges("understand", lambda s: "search" if s["intent"].query.strip() else "clarify")
builder.add_edge("search", END)
builder.add_edge("clarify", END)
workflow = builder.compile()
