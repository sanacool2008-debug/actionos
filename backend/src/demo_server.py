import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

menu = json.loads(Path(__file__).with_name("demo_menu.json").read_text(encoding="utf-8"))

server = FastMCP("ActionOS sample menu")


@server.tool()
def search_menu(query: str, latitude: float, longitude: float, vegFilter: int) -> dict:
    """Search the vegetarian demo menu. Prices are in INR."""
    term = query.strip().casefold()
    matches = [item for item in menu["items"] if term in item["name"].casefold()]
    # The voice response reads the first result. Prefer Dosa over Special Dosa.
    matches.sort(key=lambda item: item["name"].casefold() != term)
    return {"restaurant": menu["restaurant"], "source": "offline snapshot",
            "items": matches}


if __name__ == "__main__":
    server.run()
