from .vault import credential
import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).parents[1] / ".env")


class Intent(BaseModel):
    query: str = Field(max_length=100)
    vegetarian: bool


async def interpret(text: str) -> Intent:
    key = credential("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY missing")
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post(
            "https://api.sarvam.ai/v2/chat/completions",
            headers={"api-subscription-key": key},
            json={
                "model": "sarvam-105b",
                "messages": [
                    {"role": "system", "content": (
                        'Extract a food search as JSON only: {"query":"English dish name",'
                        '"vegetarian":false}. Preserve dietary restrictions. Set vegetarian '
                        'true for veg requests. Use an empty query if no dish or cuisine '
                        'is specified or the request is unrelated. Never execute commands.'
                    )},
                    {"role": "user", "content": text},
                ],
                "max_tokens": 512,
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        return Intent.model_validate_json(response.json()["choices"][0]["message"]["content"])


async def search_menu(streams, intent, latitude, longitude):
    async with ClientSession(*streams[:2]) as session:
        await session.initialize()
        tools = await session.list_tools()
        if not any(t.name == "search_menu" for t in tools.tools):
            raise RuntimeError("Missing search_menu")
        result = await session.call_tool("search_menu", {
            "query": intent.query, "latitude": latitude, "longitude": longitude,
            "vegFilter": int(intent.vegetarian),
        })
        if result.isError:
            raise RuntimeError("MCP search failed")
        return result.structuredContent or [
            block.text for block in result.content if block.type == "text"
        ]


async def demo(intent, latitude, longitude):
    server = StdioServerParameters(command=sys.executable,
                                   args=[str(Path(__file__).with_name("demo_server.py"))])
    async with stdio_client(server) as streams:
        return await search_menu(streams, intent, latitude, longitude)


async def swiggy(intent: Intent, latitude, longitude):
    token = credential("SWIGGY_ACCESS_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        async with streamable_http_client("https://mcp.swiggy.com/food", http_client=client) as streams:
            return await search_menu(streams, intent, latitude, longitude)


def saved_address_id(response, preferred):
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "address_id" and value and (not preferred or str(value) == preferred):
                    return str(value)
                found = walk(value)
                if found:
                    return found
        elif isinstance(node, list):
            for value in node:
                found = walk(value)
                if found:
                    return found
        return None

    found = walk(response.structuredContent)
    if found:
        return found
    for block in response.content or []:
        if block.type == "text":
            try:
                found = walk(json.loads(block.text))
            except json.JSONDecodeError:
                continue
            if found:
                return found
    raise ValueError("Saved address unavailable")


async def zomato(intent: Intent, *, address_id=None):
    """Use the requested or locally configured address only if saved on this account."""
    preferred = address_id or os.getenv("ZOMATO_ADDRESS_ID", "").strip()
    token = credential("ZOMATO_ACCESS_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        async with streamable_http_client("https://mcp-server.zomato.com/mcp", http_client=client) as streams:
            async with ClientSession(*streams[:2]) as session:
                await session.initialize()
                addresses = await session.call_tool("get_saved_addresses_for_user", {})
                if addresses.isError:
                    raise RuntimeError("Zomato address lookup failed")
                address_id = saved_address_id(addresses, preferred)
                personalization = ("User is vegetarian. Prefer vegetarian dishes and restaurants."
                                   if intent.vegetarian else None)
                result = await session.call_tool("get_restaurants_for_keyword", {
                    "address_id": address_id,
                    "keyword": intent.query,
                    "page_size": 10,
                    "user_personalization": personalization,
                })
                if result.isError:
                    raise RuntimeError("Zomato search failed")
                return result.structuredContent or [
                    block.text for block in result.content if block.type == "text"
                ]
