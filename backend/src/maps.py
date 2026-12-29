"""Single-session route preview. Google credentials never leave the server."""
import asyncio
import io
import os
from typing import Literal

import httpx
import polyline
from fastapi import HTTPException, Response
from PIL import Image
from pydantic import BaseModel, Field

from . import memory, panel
from .guest import active

_image = None


def preview(place):
    panel.select("maps")
    panel.current_screen()["maps"] = {"status": "confirm", "place": place.strip()[:100]}
    return dict(panel.current_screen())


def coordinates(lat, lng):
    lat, lng = float(lat), float(lng)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError
    return {"latitude": lat, "longitude": lng}


def validate_image(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.format != "JPEG" or image.size != (512, 260):
            raise ValueError
        image.load()


class MapError(Exception):
    pass


def checked(response):
    if response.status_code == 400:
        raise MapError("Google rejected the map request. Try another destination.")
    if response.status_code == 429:
        raise MapError("Google Maps quota reached. Try again later.")
    if response.status_code in (401, 403):
        raise MapError("Maps access denied. Check key, APIs and billing.")
    response.raise_for_status()
    return response


def static_url(params, encoded):
    """Keep both endpoints and measure the URL after percent encoding."""
    base = "https://maps.googleapis.com/maps/api/staticmap"
    if not encoded:
        return httpx.URL(base, params=params)
    points = None
    stride = 1
    while True:
        path = "color:0x2266ffff|weight:4|enc:" + encoded
        if len(path) <= 16384:
            url = httpx.URL(base, params=[*params, ("path", path)])
            if len(str(url)) <= 16384:
                return url
        if points is None:
            points = polyline.decode(encoded)
        if stride >= len(points) - 1:
            raise MapError("Route too large to display.")
        stride *= 2
        encoded = polyline.encode(points[:-1:stride] + points[-1:])


async def show_route(client, key, start, place, end=None):
    origin = f"{start['latitude']},{start['longitude']}"
    params = [("size", "512x260"), ("format", "jpg"), ("markers", "color:green|label:A|" + origin)]
    summary = "Starting point"
    encoded = None
    if place and end is None:
        headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": "places.location"}
        found = checked(await client.post("https://places.googleapis.com/v1/places:searchText",
            headers=headers, json={"textQuery": place, "maxResultCount": 1,
            "locationBias": {"circle": {"center": start, "radius": 30000}}})).json()
        if not found.get("places"):
            raise MapError("Place not found. Try adding the city.")
        point = found["places"][0]["location"]
        end = coordinates(point["latitude"], point["longitude"])
    if end is not None:
        headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": "routes.polyline.encodedPolyline,routes.distanceMeters"}
        result = checked(await client.post("https://routes.googleapis.com/directions/v2:computeRoutes",
            headers=headers, json={"origin": {"location": {"latLng": start}},
            "destination": {"location": {"latLng": end}}, "travelMode": "DRIVE"})).json()
        if not result.get("routes"):
            raise MapError("No driving route found.")
        route = result["routes"][0]
        summary = f"{route['distanceMeters']/1000:.1f} km to {place}"
        params.append(("markers", f"color:red|label:B|{end['latitude']},{end['longitude']}"))
        encoded = route["polyline"]["encodedPolyline"]
    else:
        params.extend([("center", origin), ("zoom", "14")])
    params.append(("key", key))
    url = await asyncio.to_thread(static_url, params, encoded)
    image = checked(await client.get(url))
    if image.headers.get("X-Staticmap-API-Warning"):
        raise MapError("Incomplete Google map. Try another destination.")
    await asyncio.to_thread(validate_image, image.content)
    return summary, image.content, end or start


class RequestMap(BaseModel):
    place: str = Field(default="", max_length=100)
    event: str | None = None


@panel.router.post("/maps")
async def go(request: RequestMap):
    global _image
    place = request.place.strip()
    destination = None
    if request.event is not None:
        data = panel.current_screen().get("maps", {})
        if panel.current_screen()["event"] != request.event or data.get("status") != "confirm":
            raise HTTPException(409, "Destination changed")
        place = data["place"]
        destination = data.get("destination")
    ticket = panel.select("maps")["event"]
    panel.current_screen()["maps"] = {"status": "loading", "place": place}
    guest = active.get()
    if guest:
        guest.image = None
    else:
        _image = None
    snapshot = await asyncio.to_thread(memory.load) if place else None
    try:
        start = coordinates("9.9252", "78.1198") if guest else coordinates(os.environ["MAP_START_LAT"], os.environ["MAP_START_LNG"])
        key = os.environ["DEMO_GOOGLE_MAPS_API_KEY" if active.get() else "GOOGLE_MAPS_API_KEY"].strip()
        if not key:
            raise ValueError
    except (KeyError, ValueError):
        message = ("Maps is not configured for this demo." if guest else
                   "Set Google Maps key and start coordinates in backend/.env.")
    else:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                summary, image, center = await show_route(client, key, start, place, destination)
            message = None
        except MapError as exc:
            message = str(exc)
        except httpx.HTTPError:
            message = "Maps unavailable. Check network and retry."
        except (ValueError, KeyError, IndexError, TypeError, AttributeError, OSError, Image.DecompressionBombError):
            message = "Invalid map response. Try again."
    if panel.current_screen()["event"] != ticket:
        raise HTTPException(409, "Screen changed")
    event = panel.select("maps")["event"]
    if not message:
        if guest:
            guest.image = (event, image, center)
        else:
            _image = (event, image, center)
    panel.current_screen()["maps"] = {"status": "error" if message else "ready", "place": place,
                             "message": message or summary}
    if not message and snapshot:
        await asyncio.to_thread(memory.remember_map, snapshot, place)
        if panel.current_screen()["event"] != event:
            raise HTTPException(409, "Screen changed")
    return dict(panel.current_screen())


class SpotAction(BaseModel):
    event: str
    action: Literal["open", "back", "page", "select"]
    index: int | None = Field(default=None, ge=0, le=9)


async def nearby(center):
    headers = {"X-Goog-Api-Key": os.environ["DEMO_GOOGLE_MAPS_API_KEY" if active.get() else "GOOGLE_MAPS_API_KEY"].strip(),
               "X-Goog-FieldMask": "places.displayName,places.location,places.rating"}
    body = {"includedTypes": ["tourist_attraction"], "rankPreference": "POPULARITY",
            "maxResultCount": 10, "languageCode": "en",
            "locationRestriction": {"circle": {"center": center, "radius": 15000}}}
    async with httpx.AsyncClient(timeout=10) as client:
        result = checked(await client.post("https://places.googleapis.com/v1/places:searchNearby",
                                           headers=headers, json=body)).json()
    spots = []
    for item in result.get("places", [])[:10]:
        point = item["location"]
        name = " ".join(item["displayName"]["text"].split())[:100]
        rating = item.get("rating")
        if name:
            spots.append({"name": name, "rating": f"{float(rating):.1f} / 5" if rating else "Unrated",
                          "location": coordinates(point["latitude"], point["longitude"])})
    return spots


@panel.router.post("/maps/spots")
async def spot_action(request: SpotAction):
    image_data = active.get().image if active.get() else _image
    data = panel.current_screen().get("maps", {})
    if (panel.current_screen()["event"] != request.event or data.get("status") != "ready"
            or not image_data or image_data[0] != request.event):
        raise HTTPException(409, "Map changed")
    view = data.get("view", "map")
    spots = data.get("spots", [])
    if request.action == "open" and view == "map":
        if spots:
            data.update(view="first")
        else:
            data.update(view="search", notice="Finding attractions nearby...")
            try:
                spots = await nearby(image_data[2])
                notice = "" if spots else "No attractions found within 15 km."
            except MapError as exc:
                notice = str(exc)
            except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                notice = "Nearby search unavailable. Go back and retry."
            if panel.current_screen().get("maps") is not data or data["view"] != "search":
                raise HTTPException(409, "Map changed")
            data.update(view="first", spots=spots, notice=notice)
    elif request.action == "back" and view in ("first", "second"):
        data.update(view="map")
    elif request.action == "page" and len(spots) > 5 and view in ("first", "second"):
        data.update(view="second" if view == "first" else "first")
    elif request.action == "select" and view in ("first", "second"):
        i = request.index
        if i is None or i >= len(spots) or (i >= 5) != (view == "second"):
            raise HTTPException(409, "Place changed")
        preview(spots[i]["name"])
        panel.current_screen()["maps"]["destination"] = spots[i]["location"]
    else:
        raise HTTPException(409, "Map view changed")
    return dict(panel.current_screen())


@panel.router.get("/maps/{event}.jpg")
async def picture(event: str):
    image_data = active.get().image if active.get() else _image
    if not image_data or event != panel.current_screen()["event"] or event != image_data[0]:
        raise HTTPException(404)
    return Response(image_data[1], media_type="image/jpeg", headers={"Cache-Control": "no-store"})
