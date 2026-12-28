import io
import unittest
import zlib
from unittest.mock import patch

import httpx
from PIL import Image
from backend import panel_bridge
from backend.src import maps, panel


def jpeg():
    out = io.BytesIO()
    Image.new("RGB", (512, 260), "white").save(out, "JPEG")
    return out.getvalue()


class MapTests(unittest.IsolatedAsyncioTestCase):
    async def test_map_speech_uses_current_command(self):
        from backend.src import speaker
        history = {"active": 1, "turns": [{"assistant": "வணக்கம்"}]}
        cases = [
            ("Navigate to Chennai", "ta-IN", "en-IN"),
            ("Show me directions to Madurai Airport", "en-IN", "en-IN"),
            ("Show me directions to சென்னை", "ta-IN", "en-IN"),
            ("சென்னைக்கு வழி காட்டு", "en-IN", "ta-IN"),
            ("Chennai ku route sollu", "en-IN", "ta-IN"),
            ("Show me the route in Tamil", "en-IN", "ta-IN"),
        ]
        with patch.object(speaker.memory, "load", return_value=(1, history)), \
             patch.object(speaker.voice, "sarvam") as model:
            for text, detected, expected in cases:
                with self.subTest(text=text):
                    model.return_value = {"choices": [{"message": {"content":
                        '{"tab":"maps","query":"Chennai"}'}}]}
                    plan = await speaker.plan_reply(text, detected)
                    self.assertEqual(plan.language, expected)
                    if expected == "ta-IN":
                        self.assertEqual(plan.reply, "இடம் சரியா இருந்தா, பட்டனை அழுத்துங்க.")
                    self.assertEqual(bool(speaker.is_tamil(plan.reply, None)), expected == "ta-IN")
                    self.assertEqual(plan.query, "Chennai")

    def test_long_route_preserves_endpoints(self):
        points = [(round(9 + i * 0.00015, 5), round(78 + i * 0.00015, 5)) for i in range(7000)]
        encoded = maps.polyline.encode(points)
        url = maps.static_url([("key", "test")], encoded)
        self.assertLessEqual(len(str(url)), 16384)
        reduced = maps.polyline.decode(url.params["path"].split("enc:")[1])
        self.assertLess(len(reduced), len(points))
        self.assertEqual([reduced[0], reduced[-1]], [points[0], points[-1]])

    async def test_preview_and_route(self):
        def respond(req):
            if req.url.host.startswith("places."):
                return httpx.Response(200, json={"places":[{"location":{"latitude":10,"longitude":78}}]})
            if req.url.host.startswith("routes."):
                return httpx.Response(200, json={"routes":[{"distanceMeters":2500,
                    "polyline":{"encodedPolyline":"a?@+"}}]})
            self.assertIn("enc:a?@+",req.url.params["path"])
            self.assertEqual(len(req.url.params.get_list("markers")),2)
            return httpx.Response(200, content=jpeg())

        ticket = panel.route("Directions to Madurai Junction")
        self.assertEqual(ticket["maps"]["place"], "Madurai Junction")
        client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        with patch.dict("os.environ", GOOGLE_MAPS_API_KEY="test", MAP_START_LAT="9", MAP_START_LNG="78"), patch.object(httpx,"AsyncClient",return_value=client):
            state = await maps.go(maps.RequestMap(event=ticket["event"]))
        self.assertEqual(state["maps"]["message"], "2.5 km to Madurai Junction")
        self.assertEqual((await maps.picture(state["event"])).body, jpeg())
        with self.assertRaises(maps.HTTPException):
            await maps.go(maps.RequestMap(event=ticket["event"]))
        panel.select("home")

    async def test_start_and_errors(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:
                httpx.Response(200, content=jpeg()) if "center" in r.url.params else httpx.Response(200,json={}))) as client:
            start = maps.coordinates(9,78)
            self.assertEqual((await maps.show_route(client,"test",start,""))[0],"Starting point")
            with self.assertRaisesRegex(maps.MapError,"Place not found"):
                await maps.show_route(client,"test",start,"missing")

    def test_usb(self):
        pixels = bytearray()
        class Port:
            def write(self, data):
                for line in data.splitlines():
                    if line.startswith(b"PX "):
                        pixels.extend(bytes.fromhex(line[3:].decode()))
                    if line.startswith(b"MAP_END"):
                        self.reply = b"DISPLAYED abcd"
                        assert int(line.split()[1],16) == zlib.crc32(pixels)
                    if line == b"MAP_ACK":
                        self.reply = f"PIXELS {len(pixels)}".encode()
            def readline(self):
                return self.reply
        with patch.object(panel_bridge, "urlopen", return_value=io.BytesIO(jpeg())):
            panel_bridge.transfer_map(Port(), {"event":"abcd","maps":{"status":"ready","message":"Map"}})
        self.assertEqual(pixels, b"\xff"*266240)
