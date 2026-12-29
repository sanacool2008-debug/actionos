import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.src import demo, memory, panel, research, speaker, vault
from backend.src.guest import active


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DEMO_SARVAM_API_KEY="synthetic-test-key"))
        self.enterContext(patch.dict(demo.visitors, clear=True))
        self.enterContext(patch.object(demo, "usage", demo.deque()))
        self.a, self.b = TestClient(demo.app, base_url="https://testserver"), TestClient(
            demo.app, base_url="https://testserver")
        for client in (self.a, self.b):
            page = client.get("/")
            self.assertIn("demo.js", page.text)
            self.assertNotIn("setup.js", page.text)
            self.assertIn("httponly", page.headers["set-cookie"].lower())
        self.guest = demo.visitors[self.a.cookies[demo.COOKIE]]

    def test_routes_and_credentials(self):
        for path in ("/entries", "/pair", "/tasks", "/food/search", "/voice/audio", "/panel/setup.js"):
            self.assertEqual(self.a.get(path).status_code, 404)
        with patch.dict(os.environ, SARVAM_API_KEY="personal", DEMO_SARVAM_API_KEY="demo",
                        LINKEDIN_ACCESS_TOKEN="personal", ZOMATO_ACCESS_TOKEN="personal"):
            token = active.set(self.guest)
            try:
                self.assertEqual(vault.credential("SARVAM_API_KEY"), "demo")
                for key in ("ZOMATO_ACCESS_TOKEN", "LINKEDIN_ACCESS_TOKEN"):
                    self.assertIsNone(vault.credential(key))
            finally:
                active.reset(token)

    def test_simulated_draft_never_publishes(self):
        self.guest.screen.update(tab="linkedin", page=92, research=dict(status="draft", text="Private"))
        change = dict(event=self.guest.screen["event"], text="Edited")
        self.assertEqual(self.b.post("/draft", json=change).status_code, 409)
        result = self.a.post("/draft", json=change).json()
        self.assertEqual(result["research"]["text"], "Edited")
        decision = dict(event=result["event"], action="approve")
        with patch.object(research, "publish") as publish:
            self.assertEqual(self.b.post("/linkedin/decision", json=decision).status_code, 409)
            response = self.a.post("/linkedin/decision", json=decision)
            self.assertEqual(response.json()["research"]["status"], "simulated")
            self.assertEqual(self.a.post("/linkedin/decision", json=decision).status_code, 409)
            publish.assert_not_awaited()

    def test_food_and_memory_are_private(self):
        before = dict(panel.current)
        with patch.object(speaker, "plan_reply", return_value=speaker.VoicePlan(
                tab="zomato", query="dosa", reply="Test", language="en-IN")) as plan:
            plan.return_value._version = 0
            with patch.object(demo.voice, "sarvam", return_value={"transcript": "Get dosa"}), \
                 patch.object(demo.voice, "speak", return_value="test"):
                self.a.post("/voice?provider=zomato", content=b"x"*200,
                            headers={"content-type": "audio/webm"}).raise_for_status()
        food = self.a.get("/screen").json()["food"]
        self.assertTrue(food["simulated"])
        self.assertTrue(food["items"])
        self.assertEqual(self.b.get("/screen").json()["tab"], "home")
        self.assertEqual(panel.current, before)
        for guest in demo.visitors.values():
            token = active.set(guest)
            try:
                self.assertEqual(bool(memory.load()[1]["turns"]), guest is self.guest)
            finally:
                active.reset(token)

    def test_private_map_and_briefing(self):
        event = self.guest.screen["event"]
        self.guest.image = (event, b"map", {})
        self.assertEqual(self.a.get(f"/maps/{event}.jpg").content, b"map")
        self.assertEqual(self.b.get(f"/maps/{event}.jpg").status_code, 404)
        self.guest.briefing = (event, "Guest A only", [{}])
        self.assertNotIn("Guest A only", self.b.get("/screen").text)

    def test_expiration_and_limits(self):
        self.guest.requests = demo.LIMIT
        self.assertEqual(self.a.post("/ask", json={"text":"hello"}).status_code, 429)
        self.b.post("/menu", json={"text":"Idli"}).raise_for_status()
        self.guest.database.touch()
        self.guest.created -= demo.TTL
        self.assertEqual(self.a.get("/screen").status_code, 401)
        self.assertFalse(self.guest.database.exists())
