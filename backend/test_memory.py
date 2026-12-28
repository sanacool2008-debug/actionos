import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.src import memory, panel
from backend.src.main import app
from backend.src.speaker import VoicePlan


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, APARNA_MEMORY_PATH=str(Path(folder) / "memory.db"),
                                     ZOMATO_ACCESS_TOKEN="test"))
        self.enterContext(patch.dict(panel.current))
        self.client = TestClient(app)
        self.sarvam = self.enterContext(patch("backend.src.voice.sarvam", new_callable=AsyncMock))

    def turn(self, text, tab="chat", **fields):
        plan = dict(tab=tab, language="en-IN", reply="Let's explore that.", **fields)
        self.sarvam.reset_mock()
        self.sarvam.side_effect = [{"transcript": text}, {"choices": [{"message": {
            "content": json.dumps(plan)}}]}, {"audios": ["test"]}]
        response = self.client.post("/voice", content=b"x"*120, headers={"content-type": "audio/wav"})
        self.assertEqual(response.status_code, 200, response.text)
        prompt = self.sarvam.await_args_list[1].kwargs["json"]["messages"][1]["content"]
        return json.loads(prompt.splitlines()[0])["history"]

    def test_follow_up_language_survives_idle_and_resets(self):
        import asyncio
        from backend.src.speaker import plan_reply
        def turn(text, detected, planned, expected, tab="maps"):
            self.sarvam.side_effect = None
            self.sarvam.return_value = {"choices":[{"message":{"content":json.dumps(dict(
                tab=tab, query="Chennai", language=planned, reply="சரி", english_reply="Okay."))}}]}
            plan = asyncio.run(plan_reply(text, detected))
            self.assertEqual(plan.language, expected)
            asyncio.run(plan.remember(text, plan.reply))
            self.assertEqual(memory.load()[1]["last_language"], expected)
            return plan
        turn("Chennai ku route sollu", "en-IN", "en-IN", "ta-IN")
        with memory.database() as db:
            db.execute("UPDATE sessions SET updated=0")
        self.assertIsNone(memory.load()[1]["active"])
        turn("Madurai", "en-IN", "en-IN", "ta-IN")
        turn("Show me directions to Chennai", "ta-IN", "ta-IN", "en-IN")
        follow = turn("Next", "ta-IN", "ta-IN", "en-IN", "chat")
        self.assertEqual(follow.reply, "Okay.")
        turn("Switch to Tamil", "en-IN", "en-IN", "ta-IN")
        memory.control("new")
        self.assertIsNone(memory.load()[1]["last_language"])

    def test_retention(self):
        for n in range(4):
            with patch("backend.src.memory.time.time", return_value=10000 + n*901):
                self.turn(str(n), facts={str(n): "value"}, summary=str(n))
        version, data = memory.load()
        self.assertEqual([s["summary"] for s in data["sessions"]], ["3","2","1"])
        self.assertEqual([t["user"] for t in data["turns"]], ["1","2","3"])
        with memory.database() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM facts").fetchone()[0], 3)
        memory.control("forget")
        self.assertEqual(len(memory.load()[1]["turns"]), 2)
        memory.control("clear")
        memory.save(version, None, "late", VoicePlan(tab="chat", reply="ok", language="en-IN"), "ok")
        self.assertEqual(memory.load()[1]["sessions"], [])

    def test_context(self):
        event = panel.current["event"]
        self.turn("I work in Salesforce", facts={"role":"developer"}, summary="Salesforce")
        self.assertEqual(panel.current["event"], event)
        memory.control("new")
        history = self.turn("what did we discuss?")
        self.assertIsNone(history["active"])
        self.assertEqual(history["sessions"][0]["facts"], {"role":"developer"})
        self.assertEqual(history["turns"][0]["user"], "I work in Salesforce")
        with patch("backend.src.research.run", new_callable=AsyncMock) as run:
            run.return_value = ({"research":{"status":"ready"}}, "Latest updates")
            self.turn("latest news about that", "news", query="Salesforce")
            run.assert_awaited_once_with("news", "Salesforce", False)
            run.return_value = ({"research":{"status":"draft", "text":"My draft"}}, "Review it")
            self.turn("turn this into a post", "linkedin", query="Salesforce")
            run.assert_awaited_with("linkedin", "Salesforce", False)
        self.assertEqual(memory.load()[1]["last_draft"], "My draft")

    def test_no_dish_keeps_conversation_on_current_screen(self):
        event = panel.current["event"]
        with patch("backend.src.providers.zomato") as search:
            self.turn("Can we talk about dinner?", "zomato", query=None, vegetarian=None, facts=None)
            self.assertEqual(panel.current["event"], event)
            search.assert_not_called()
            self.assertEqual(memory.load()[1]["turns"][-1]["intent"], "chat")

    def test_food(self):
        self.turn("I am vegetarian", facts={"diet":"vegetarian"})
        with patch("backend.src.providers.zomato", new_callable=AsyncMock) as search:
            search.return_value = {"results":[{"name":"Cafe","items":[
                {"name":"Dosa","price":120},{"name":"Dosa","price":200}]}]}
            history = self.turn("find dosa below 150", "zomato", query="Dosa under 150 rupees nearby", vegetarian=True, max_price=150)
            self.assertEqual(search.await_args.args[0].query, "Dosa")
            self.assertEqual(history["sessions"][0]["facts"]["diet"], "vegetarian")
            self.assertTrue(search.await_args.args[0].vegetarian)
            self.assertEqual([i["paise"] for i in panel.current["food"]["items"]], [12000])

    def test_restart_and_voice_controls(self):
        self.turn("Remember my interest in robotics", facts={"interest":"robotics"})
        output = subprocess.check_output([sys.executable, "-c",
            "from backend.src.memory import load; print(load()[1]['sessions'][0]['facts']['interest'])"])
        self.assertEqual(output.strip(), b"robotics")
        for text, count in [("Start a new conversation", 1), ("Forget our last conversation.", 0),
                            ("Aparna, clear your memory!", 0)]:
            self.sarvam.side_effect = [{"transcript":text}, {"audios":["test"]}]
            response = self.client.post("/voice", content=b"x"*120, headers={"content-type":"audio/wav"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(memory.load()[1]["sessions"]), count)

    def test_edit_requires_new_display_approval(self):
        from backend.src.research import update
        draft = update("linkedin", "draft", "My original draft")
        with patch("backend.src.research.run", return_value=(draft, "Please review")):
            self.turn("write a post", "linkedin", query="Robots")
        plan = dict(tab="edit", language="en-IN", reply="I'll revise it.")
        self.sarvam.side_effect = [{"transcript":"make it shorter"},
            {"choices":[{"message":{"content":json.dumps(plan)}}]},
            {"choices":[{"message":{"content":"Short post."}}]}, {"audios":["test"]}]
        with patch("backend.src.research.publish") as publish:
            response = self.client.post("/voice", content=b"x"*120, headers={"content-type":"audio/wav"})
            self.assertEqual(response.status_code, 200)
            self.assertNotEqual(panel.current["event"], draft["event"])
            self.assertEqual(panel.current["research"]["status"], "draft")
            self.assertEqual(memory.load()[1]["last_draft"], "Short post.")
            publish.assert_not_called()

    def test_unavailable_database(self):
        with patch.dict(os.environ, APARNA_MEMORY_PATH=os.path.dirname(os.environ["APARNA_MEMORY_PATH"])):
            self.assertEqual(self.turn("hello"), {})
