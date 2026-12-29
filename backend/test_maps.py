import json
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
    async def test_favourites(self):
        center = maps.coordinates(10,78)
        with patch.dict(panel.current), patch.object(maps, "_image"), patch.object(maps, "nearby") as nearby:
            event = panel.select("maps")["event"]
            panel.current["maps"] = {"status":"ready","place":"City"}
            maps._image = (event, b"jpeg", center)
            nearby.return_value = [dict(name=f"Place {i}", rating="4.5 / 5",
                                        location=maps.coordinates(11, i)) for i in range(7)]
            async def tap(action, index=None):
                return await maps.spot_action(maps.SpotAction(event=event,action=action,index=index))
            await tap("open")
            await tap("back")
            await tap("open")
            state = await tap("page")
            nearby.assert_awaited_once_with(center)
            self.assertEqual(state["maps"]["view"],"second")
            with self.assertRaises(maps.HTTPException):
                await tap("select",0)
            chosen = await tap("select",6)
            self.assertEqual(chosen["maps"]["destination"],maps.coordinates(11,6))
            self.assertEqual(chosen["maps"]["status"],"confirm")
            with self.assertRaises(maps.HTTPException):
                await tap("back")

    async def test_spots_wire(self):
        from unittest.mock import Mock
        port = Mock()
        port.readline.return_value = b"SPOT_SHOWN abcd\n"
        panel_bridge.spots_view(port, {"event":"abcd","maps":{"view":"first","spots":[
            {"name":"Museum","rating":"4.5 / 5"}]}})
        self.assertEqual([c.args[0] for c in port.write.call_args_list], [
            b"SPOTS abcd 0 1 1 \n", b"SPOT_ROW 4.5 / 5|Museum\n", b"SPOT_VIEW abcd\n"])

    async def test_map_speech_uses_current_command(self):
        from backend.src import speaker
        history = {"active": 1, "last_language": "ta-IN", "turns": [{"assistant": "வணக்கம்"}]}
        cases = [
            ("I go to Chennai", "en-IN", "en-IN"),
            ("I want to go to Chennai", "en-IN", "en-IN"),
            ("I want to go to சென்னை", "ta-IN", "en-IN"),
            ("I'm heading to Chennai", "en-IN", "en-IN"),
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
                        json.dumps(dict(tab="maps",query="Chennai",language=expected))}}]}
                    plan = await speaker.plan_reply(text, detected)
                    self.assertEqual(plan.language, expected)
                    if expected == "ta-IN":
                        self.assertEqual(plan.reply, "இடம் சரியா இருந்தா, பட்டனை அழுத்துங்க.")
                    else:
                        self.assertEqual(plan.reply, "Check the destination and tap Go.")
                    self.assertEqual(bool(speaker.contains_tamil(plan.reply)), expected == "ta-IN")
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
        with patch.dict("os.environ", GOOGLE_MAPS_API_KEY="test", MAP_START_LAT="9", MAP_START_LNG="78"), \
             patch.object(maps.memory, "load", return_value=(None, {})), \
             patch.object(httpx,"AsyncClient",return_value=client):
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

    def test_touch_keyboard(self):
        from unittest.mock import Mock
        port = Mock()
        panel_bridge.transfer_map(port, {"event":"abcd", "maps":{
            "status":"error","message":"No route", "place":"Chennai Airport"}})
        self.assertEqual(port.write.call_args_list[0].args[0], b"MAP_NAME Chennai Airport\n")
        self.assertEqual(panel_bridge.map_request("MAP_TYPED Gate 2, Chennai", "abcd"),
                         {"place":"Gate 2, Chennai"})
        self.assertEqual(panel_bridge.map_request("MAP_GO abcd", "abcd"), {"event":"abcd"})
        for invalid in ("MAP_GO expired", "MAP_TYPED   ", "MAP_TYPED " + "a"*101, "MAP_TYPED a\nb"):
            self.assertIsNone(panel_bridge.map_request(invalid, "abcd"))

    def test_map_navigation_priority(self):
        state = {"event":"ready","maps":{"status":"ready","place":"Chennai"}}
        policy = panel_bridge.map_update_only
        self.assertTrue(policy(state, None, None, None))  # reconnect
        self.assertTrue(policy(state, "ready", None, None))  # retry
        self.assertTrue(policy(state, "preview", "ready", None))  # Go on P4
        self.assertTrue(policy(state, "loading", None, "Chennai"))
        self.assertFalse(policy(state, "home", None, None))
        state["maps"]["status"] = "confirm"
        self.assertFalse(policy(state, "home", None, "Chennai"))

    def test_background_transfer_ack(self):
        from unittest.mock import Mock
        port = Mock()
        port.readline.side_effect = [b"MAP_CACHED old", b"MAP_CACHED abc"]
        self.assertFalse(panel_bridge.map_ack(port,b"DISPLAYED abc", b"MAP_CACHED abc"))
        panel_bridge.transfer_map(port, {"event":"abc","maps":{"status":"confirm","place":"Madurai"}}, update=True)
        port.write.assert_called_with(b"MAP_UPDATE abc confirm Madurai\n")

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
