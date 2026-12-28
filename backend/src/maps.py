"""Single-session route preview. Google credentials never leave the server."""
import asyncio
import io
import os

import httpx
import polyline
from fastapi import HTTPException, Response
from PIL import Image
from pydantic import BaseModel, Field

from . import panel

_image = None


def preview(place):
    panel.select("maps")
    panel.current["maps"] = {"status": "confirm", "place": place.strip()[:100]}
    return dict(panel.current)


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


async def show_route(client, key, start, place):
    origin = f"{start['latitude']},{start['longitude']}"
    params = [("size", "512x260"), ("format", "jpg"), ("markers", "color:green|label:A|" + origin)]
    summary = "Starting point"
    encoded = None
    if place:
        headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": "places.location"}
        found = checked(await client.post("https://places.googleapis.com/v1/places:searchText",
            headers=headers, json={"textQuery": place, "maxResultCount": 1,
            "locationBias": {"circle": {"center": start, "radius": 30000}}})).json()
        if not found.get("places"):
            raise MapError("Place not found. Try adding the city.")
        point = found["places"][0]["location"]
        end = coordinates(point["latitude"], point["longitude"])
        headers["X-Goog-FieldMask"] = "routes.polyline.encodedPolyline,routes.distanceMeters"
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
    return summary, image.content


class RequestMap(BaseModel):
    place: str = Field(default="", max_length=100)
    event: str | None = None


@panel.router.post("/maps")
async def go(request: RequestMap):
    global _image
    place = request.place.strip()
    if request.event is not None:
        data = panel.current.get("maps", {})
        if panel.current["event"] != request.event or data.get("status") != "confirm":
            raise HTTPException(409, "Destination changed")
        place = data["place"]
    ticket = panel.select("maps")["event"]
    panel.current["maps"] = {"status": "loading", "place": place}
    _image = None
    try:
        start = coordinates(os.environ["MAP_START_LAT"], os.environ["MAP_START_LNG"])
        key = os.environ["GOOGLE_MAPS_API_KEY"].strip()
        if not key:
            raise ValueError
    except (KeyError, ValueError):
        message = "Set Google Maps key and start coordinates in backend/.env."
    else:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                summary, image = await show_route(client, key, start, place)
            message = None
        except MapError as exc:
            message = str(exc)
        except httpx.HTTPError:
            message = "Maps unavailable. Check network and retry."
        except (ValueError, KeyError, IndexError, TypeError, AttributeError, OSError, Image.DecompressionBombError):
            message = "Invalid map response. Try again."
    if panel.current["event"] != ticket:
        raise HTTPException(409, "Screen changed")
    event = panel.select("maps")["event"]
    if not message:
        _image = (event, image)
    panel.current["maps"] = {"status": "error" if message else "ready", "place": place,
                             "message": message or summary}
    return dict(panel.current)


@panel.router.get("/maps/{event}.jpg")
async def picture(event: str):
    if not _image or event != panel.current["event"] or event != _image[0]:
        raise HTTPException(404)
    return Response(_image[1], media_type="image/jpeg", headers={"Cache-Control": "no-store"})
