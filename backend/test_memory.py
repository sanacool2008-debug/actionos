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


LANGUAGE = {"choices": [{"message": {"content": '{"language":"en-IN"}'}}]}


class MemoryTests(unittest.TestCase):
    def test_current_request_selects_briefing_or_fresh_search(self):
        from backend.src import research
        state = research.update("news", "ready", "Local weather")
        articles = [dict(title="Forecast", url="https://example.org/weather", excerpt="Rain")]
        with patch.object(research, "_briefing", (state["event"], "Local weather", articles)), \
             patch.object(research, "run", return_value=(None, "Review")) as run:
            for text in ("Use the news to create post", "Create a LinkedIn post from the news",
                         "Turn this into a LinkedIn post", "Indha news ah vachu oru post create pannu"):
                with self.subTest(text=text):
                    run.reset_mock()
                    history = self.turn(text, "linkedin", source="briefing", query="unrelated")
                    self.assertEqual(history, {})
                    run.assert_awaited_once_with("linkedin", "Local weather", False, articles=articles)
            for text, topic in [("Use renewable energy to create a post", "renewable energy"),
                                ("Write a post about this year's AI trends", "this year's AI trends"),
                                ("Write a post about news on solar power", "solar power")]:
                with self.subTest(text=text):
                    run.reset_mock()
                    self.turn(text, "linkedin", source="topic", query=topic)
                    run.assert_awaited_once_with("linkedin", topic, False)
            run.reset_mock()
            self.turn("Create a LinkedIn post", "linkedin", source="topic", query="Create a LinkedIn post")
            self.turn("Make me a social post", "linkedin", source="topic", query="unrelated")
            run.assert_not_awaited()

    def test_news_followup_uses_selected_articles_instead_of_saved_post(self):
        import asyncio
        from backend.src import research
        old = VoicePlan(tab="linkedin", query="Old topic", language="en-IN", reply="Review")
        memory.save(memory.load()[0], None, "Write a post", old, "Review", "Old draft")
        article = dict(title="New discovery", url="https://example.org/new", excerpt="New evidence")
        other = dict(title="Other", url="https://example.org/other", excerpt="Other evidence")
        with patch.object(research, "_briefing", None), \
             patch.object(research, "search", return_value=[other, article]) as search, \
             patch.object(research, "compose", side_effect=[
                 ("1. New discovery", "Science news", [article]),
                 ("Fresh draft", "Review it", [article])]) as compose:
            asyncio.run(research.run("news", "science"))
            self.sarvam.side_effect = [{"transcript": "Create a LinkedIn post for that news",
                                        "language_code": "en-IN"}, LANGUAGE, {"audios": ["test"]}]
            result = self.client.post("/voice", content=b"x"*120, headers={"content-type":"audio/wav"})
            self.assertEqual(result.status_code, 200, result.text)
            search.assert_awaited_once_with("science", True)
            compose.assert_awaited_with("1. New discovery", [article], False, False)
            self.assertEqual(panel.current["research"]["status"], "draft")
            self.assertEqual(memory.load()[1]["last_draft"], "Fresh draft")
            self.assertNotIn("excerpt", str(panel.current))

    def test_missing_briefing_does_not_search_or_edit(self):
        from backend.src import research
        panel.select("home")
        with patch.object(research, "search") as search:
            result = self.client.post("/screen", json={"text":"Create a LinkedIn post about that news"})
            self.assertEqual(result.status_code, 200)
            self.assertIn("Which news", result.json()["answer"])
            self.assertEqual(panel.current["tab"], "home")
            search.assert_not_awaited()

    def test_replaced_briefing_cannot_be_used_by_pending_request(self):
        import asyncio
        from backend.src import research, speaker
        news = research.update("news", "ready", "First story")
        request = "Turn this into a LinkedIn post"
        plan = asyncio.run(speaker.plan_reply(request, "en-IN"))
        with patch.object(research, "_briefing", (news["event"], "First story", [{}])), \
             patch.object(research, "run") as run:
            replacement = research.update("news", "ready", "Second story")
            state, answer = asyncio.run(research.execute(plan, request))
            self.assertIsNone(state)
            self.assertIn("Which news", answer)
            run.assert_not_called()
            self.assertEqual(panel.current["event"], replacement["event"])

    def test_explicit_linkedin_topic_after_news_still_searches_new_topic(self):
        from backend.src import research
        old = VoicePlan(tab="linkedin", query="Cloud", language="en-IN", reply="Review")
        memory.save(memory.load()[0], None, "Write a post", old, "Review", "Unrelated draft")
        research.update("news", "ready", "Today's weather")
        with patch.object(research, "run", return_value=(None, "No results")) as run:
            history = self.turn("Write a LinkedIn post about robotics", "linkedin", query="@briefing")
            self.assertNotIn("displayed_news", history)
            self.assertNotIn("last_draft", history)
            run.assert_awaited_once_with("linkedin", "robotics", False)
            self.turn("Create a post based on the topic of AI in education", "news", query="weather")
            run.assert_awaited_with("linkedin", "AI in education", False)

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, APARNA_MEMORY_PATH=str(Path(folder) / "memory.db"),
                                     ZOMATO_ACCESS_TOKEN="test"))
        self.enterContext(patch.dict(panel.current))
        self.client = TestClient(app)
        self.sarvam = self.enterContext(patch("backend.src.voice.sarvam", new_callable=AsyncMock))

        self.sarvam.return_value = LANGUAGE

    def turn(self, text, tab="chat", **fields):
        plan = dict(tab=tab, language="en-IN", reply="Let's explore that.", **fields)
        self.sarvam.reset_mock()
        self.sarvam.side_effect = [{"transcript": text}, {"choices": [{"message": {
            "content": json.dumps(plan)}}]}, {"audios": ["test"]}]
        response = self.client.post("/voice", content=b"x"*120, headers={"content-type": "audio/wav"})
        self.assertEqual(response.status_code, 200, response.text)
        prompt = self.sarvam.await_args_list[1].kwargs["json"]["messages"][1]["content"]
        self.sarvam.side_effect = None
        return json.loads(prompt.splitlines()[0])["history"]

    def test_follow_up_language_survives_idle_and_resets(self):
        import asyncio
        from backend.src.speaker import plan_reply
        def turn(text, detected, expected, tab="maps"):
            self.sarvam.side_effect = None
            self.sarvam.return_value = {"choices":[{"message":{"content":json.dumps(dict(
                tab=tab, query="Chennai", language="inherit" if text in ("Next", "Madurai") else expected,
                reply="சரி", english_reply="Okay."))}}]}
            plan = asyncio.run(plan_reply(text, detected))
            payload = json.loads(self.sarvam.await_args.kwargs["json"]["messages"][1]["content"].splitlines()[0])
            self.assertNotIn("last_language", payload["history"])
            self.assertNotIn("speech_hint", payload)
            self.assertEqual(plan.language, expected)
            asyncio.run(plan.remember(text, plan.reply))
            self.assertEqual(memory.load()[1]["last_language"], expected)
            return plan
        turn("Chennai ku route sollu", "en-IN", "ta-IN")
        with memory.database() as db:
            db.execute("UPDATE sessions SET updated=0")
        self.assertIsNone(memory.load()[1]["active"])
        turn("Madurai", "en-IN", "ta-IN")
        turn("Show me directions to Chennai", "ta-IN", "en-IN")
        follow = turn("Next", "ta-IN", "en-IN", "chat")
        self.assertEqual(follow.reply, "Okay.")
        turn("Switch to Tamil", "en-IN", "ta-IN")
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
            self.sarvam.side_effect = [{"transcript":"turn this into a post"}, LANGUAGE, {"audios":["test"]}]
            response = self.client.post("/voice", content=b"x"*120, headers={"content-type":"audio/wav"})
            self.assertEqual(response.status_code, 200, response.text)
            run.assert_awaited_with("linkedin", "Salesforce", False)
        self.assertEqual(memory.load()[1]["last_draft"], "My draft")

    def test_map_post_uses_completed_touch_search_across_sessions(self):
        from backend.src import maps, research
        with patch.dict(os.environ, GOOGLE_MAPS_API_KEY="test", MAP_START_LAT="9", MAP_START_LNG="78"), \
             patch.object(maps, "_image"), patch.object(maps, "show_route") as route:
            route.return_value = ("2 km", b"jpeg", {})
            self.client.post("/maps", json={"place":"Madurai Junction"}).raise_for_status()
            route.side_effect = maps.MapError("No route")
            self.client.post("/maps", json={"place":"Wrong destination"}).raise_for_status()
        maps.preview("Unconfirmed place")
        panel.select("home")
        memory.control("new")
        self.turn("Tell me about robots", summary="Robots")
        with patch.object(research, "run", return_value=(None, "Please review")) as run:
            request = {"text":"Create a post on last searched map location"}
            self.client.post("/screen", json=request).raise_for_status()
            run.assert_awaited_once_with("linkedin", "Madurai Junction", False)
            memory.control("clear")
            result = self.client.post("/screen", json=request).json()
            self.assertIn("public place", result["answer"])
            run.assert_awaited_once()

    def test_recent_draft_uses_latest_topic_and_filters_old_drafts(self):
        from backend.src import research
        memory.remember_map(memory.load(), "Madurai Junction")
        with patch.object(research, "run", return_value=(None, "Review")) as run:
            self.client.post("/screen", json={"text":"Create a post"}).raise_for_status()
            run.assert_awaited_once_with("linkedin", "Madurai Junction", False)
            self.turn("Tell me about wind turbines")
            history = self.turn("Create a LinkedIn post", "linkedin", query="Wind turbines")
            self.assertNotIn("last_draft", history)
            self.assertEqual([t["intent"] for t in history["turns"]], ["chat"])
            run.assert_awaited_with("linkedin", "Wind turbines", False)

    def test_private_map_reference_does_not_search(self):
        from backend.src import research
        memory.remember_map(memory.load(), "12 Example Street")
        with patch.object(research, "search") as search:
            result = self.client.post("/screen", json={"text":"Draft a post about my last location"})
            self.assertIn("public place", result.json()["answer"])
            search.assert_not_awaited()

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
