import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.panel_bridge import frames, display_frames
from backend.src import panel
from backend.src.main import app


def response(**fields):
    return {"choices": [{"message": {"content": json.dumps(fields)}}]}


class KitchenTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(panel.current))
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", APARNA_MEMORY_PATH=str(Path(directory) / "test.db")))
        self.sarvam = self.enterContext(patch("backend.src.voice.sarvam"))
        self.client = TestClient(app)
        self.recipe = response(dish="Lemon rice", servings=2, minutes=15,
                               ingredients=["2 cups cooked rice", "1 lemon"],
                               steps=["Juice the lemon.", "Mix with the rice."])

    def test_voice_and_display(self):
        self.sarvam.side_effect = [{"transcript":"How do I make lemon rice?"},
                                   response(tab="kitchen", query="lemon rice", language="en-IN",
                                            reply="Let's cook."), self.recipe, {"audios":["wav"]}]
        result = self.client.post("/voice", content=b"x"*150, headers={"content-type":"audio/wav"})
        self.assertEqual(result.status_code, 200, result.text)
        state = result.json()["screen"]
        self.assertEqual(state["kitchen"]["recipe"]["servings"], 2)
        lines = list(frames(state))
        self.assertTrue(lines[0].startswith("BRIEF 1 0 "))
        self.assertEqual(lines[-1], "DISPLAY")
        payload = bytes.fromhex("".join(line[5:] for line in lines[1:-1])).decode()
        self.assertIn("2 cups cooked rice", payload)
        self.assertIn("2. Mix with the rice.", payload)
        legacy = list(display_frames(state, True))
        self.assertTrue(legacy[0].startswith("BRIEF 91 0 "))
        self.assertIn(b"KITCHEN", bytes.fromhex(legacy[1][5:]))
        self.sarvam.side_effect = [{"transcript":"How much rice?"},
                                   response(tab="kitchen", query="lemon rice for 2",
                                            language="en-IN", reply="2 cups."), {"audios":["wav"]}]
        follow = self.client.post("/voice", content=b"x"*150, headers={"content-type":"audio/wav"})
        self.assertEqual(follow.json()["answer"], "2 cups.")
        self.assertEqual(panel.current["event"], state["event"])
        self.assertNotIn("kitchen", panel.select("home"))

    def test_ingredient_toggle(self):
        self.sarvam.return_value = self.recipe
        state = self.client.post("/kitchen", json={"text":"Lemon rice"}).json()
        for view in ("ingredients", "steps"):
            selection = {"event":state["event"], "view":view}
            self.assertEqual(self.client.post("/kitchen/view", json=selection).status_code, 200)
            actual = self.client.get("/screen").json()
            self.assertEqual(actual["kitchen"]["recipe"], state["kitchen"]["recipe"])
            lines = list(display_frames(actual, True))
            payload = bytes.fromhex("".join(line[5:] for line in lines[1:-1])).decode()
            self.assertEqual("2 cups cooked rice" in payload, view == "ingredients")
            self.assertEqual("Juice the lemon" in payload, view == "steps")
            mode = 4 if view == "ingredients" else 0
            self.assertTrue(next(frames(actual)).startswith(f"BRIEF 1 {mode} "))
        self.sarvam.assert_awaited_once()
        panel.select("home")
        self.assertEqual(self.client.post("/kitchen/view", json=selection).status_code, 409)

    def test_retry_and_error(self):
        self.sarvam.side_effect = [response(steps=[]), self.recipe]
        result = self.client.post("/kitchen", json={"text":"Lemon rice"})
        self.assertEqual(result.json()["kitchen"]["status"], "ready")
        self.sarvam.side_effect = TimeoutError()
        result = self.client.post("/kitchen", json={"text":"Lemon rice"})
        self.assertEqual(result.json()["kitchen"]["status"], "error")
        self.assertIsNone(result.json()["kitchen"]["recipe"])

    def test_navigation_wins(self):
        async def switch(*args, **kwargs):
            panel.select("home")
            return self.recipe
        self.sarvam.side_effect = switch
        result = self.client.post("/kitchen", json={"text":"Lemon rice"})
        self.assertEqual(result.json()["tab"], "home")
