import json
import unittest
import base64
import io
import wave
import emoji
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.src.main import app
from backend.src import panel, research, speaker
from backend.panel_bridge import frames


class ResearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_english_news_rejects_tamil_before_synthesis(self):
        rows = [dict(url="https://example.org/1", title="Report", excerpt="Report")]
        def result(summary):
            return {"choices": [{"message": {"content": "[1] New report released.\nSUMMARY: " + summary}}]}
        wrong = result("இன்றைய செய்திகள்.")
        correct = result("The latest report is out.")
        with patch.object(research.voice, "sarvam", side_effect=[wrong, correct, wrong, wrong]) as model:
            _, answer, _ = await research.compose("world news", rows, True, False)
            self.assertEqual(answer, "The latest report is out.")
            screen, fallback, _ = await research.compose("world news", rows, True, False)
            self.assertIn("New report", screen)
            self.assertIn("English summary", fallback)
            for call in model.await_args_list:
                self.assertFalse(research.has_tamil_script(str(call.kwargs["json"]["messages"])))

    async def test_news_shortening_cannot_switch_language(self):
        with patch.object(research.voice, "sarvam", return_value={
                "choices": [{"message": {"content": "செய்திகள்"}}]}):
            with self.assertRaises(ValueError):
                await research.compact_summary("Here is the original English news summary.", "en-IN")

    async def test_news_language_after_tamil_reply(self):
        history = {"last_language": "ta-IN", "turns": []}
        with patch.object(speaker.memory, "load", return_value=(1, history)), \
             patch.object(speaker.voice, "sarvam") as model:
            for language, text in [("en-IN", "Get me the latest world news"),
                                   ("ta-IN", "Show me the headlines")]:
                model.reset_mock()
                model.return_value = {"choices": [{"message": {"content": json.dumps(
                    dict(tab="news", query="world news", language="English" if language == "en-IN" else "Tamil",
                         reply="News"))}}]}
                plan = await speaker.plan_reply(text, "ta-IN")
                self.assertEqual(plan.language, language)
                model.assert_awaited_once()
                messages = model.await_args.kwargs["json"]["messages"]
                self.assertIn(speaker.LANGUAGE_POLICY, messages[0]["content"])
                self.assertEqual(json.loads(messages[1]["content"].splitlines()[0])["current_request"], text)

    async def test_office_lookup_skips_news_and_preserves_display(self):
        before = dict(panel.current)
        question = "Who is prime minister of India?"
        rows = [dict(url=f"https://{host}/", excerpt="Example holds office")
                for host in ("gov.example", "report.example")]
        reply = '{"language":"en-IN","answer":"Example holds office.","hosts":["gov.example","report.example"]}'
        with patch.object(speaker.memory, "load", return_value=(4, {"active": 2})), \
             patch.object(research, "search", return_value=rows) as search, \
             patch.object(research.voice, "sarvam", return_value={
                 "choices": [{"message": {"content": reply}}]}) as model:
            plan = await speaker.plan_reply(question, "en-IN")
            self.assertEqual((plan.tab, plan._version, plan._active), ("knowledge", 4, 2))
            self.assertEqual(await research.execute(plan, question), (None, "Example holds office."))
            search.assert_awaited_once_with("current prime minister of india", news=False)
            self.assertEqual(model.await_count, 2)
        self.assertEqual(panel.current, before)

    async def test_knowledge_rejects_missing_or_invented_sources(self):
        with patch.object(research, "search") as search, patch.object(research.voice, "sarvam") as model:
            self.assertIn("Which fact", await research.knowledge(" ", False))
            search.assert_not_awaited()
            search.return_value = [{"url": "https://example.org"}, {"url": "https://www.example.org"}]
            self.assertIn("couldn't verify", await research.knowledge("office", False))
            model.assert_not_awaited()
            search.return_value.append({"url": "https://other.org"})
            model.return_value = {"choices": [{"message": {"content":
                '{"answer":"Guess","hosts":["example.org","invented.org"]}'}}]}
            self.assertIn("couldn't verify", await research.knowledge("office", False))
            search.side_effect = TimeoutError()
            self.assertIn("முடியவில்லை", await research.knowledge("office", True))

    def test_office_lookup_excludes_news_and_personal_references(self):
        for text in ("who is the CEO of my company", "latest news about the president",
                     "who is the president of that country", "what happened today"):
            self.assertIsNone(speaker.office_question(text))

    async def test_news_retries_bad_format_without_reading_list(self):
        rows = [dict(url="https://example.org/1", title="One report", excerpt="Report")]
        replies = ["An unstructured paragraph.", "[1] One confirmed event.\nSUMMARY: A short overview."]
        with patch.object(research.voice, "sarvam", side_effect=[
                {"choices": [{"message": {"content": text}}]} for text in replies]):
            screen, speech, selected = await research.compose("event", rows, True, False)
        self.assertEqual(screen, "1. One confirmed event.")
        self.assertEqual(speech, "A short overview.")
        self.assertEqual(selected, rows)

    def test_ranked_news(self):
        rows = [dict(url=f"https://example.org/{n}") for n in range(1, 8)]
        overview = "The industry is expanding. Demand for skilled workers is rising."
        lines = ["[3] First development", "[1] Second development", "[3] Repeated source",
                 "[2] First development.", "[99] Invalid source", "[4] Third development",
                 "[5] Fourth development", "[6] Fifth development", "[7] Extra development"]
        screen, speech, selected = research.news_brief("\n".join(lines) + "\nSUMMARY: " + overview, rows)
        self.assertEqual(selected, [rows[i] for i in (2, 0, 3, 4, 5)])
        self.assertEqual(speech, overview)
        self.assertEqual(screen.split("\n\n"), [f"{i}. {word} development" for i, word in
                         enumerate(("First", "Second", "Third", "Fourth", "Fifth"), 1)])
        state = research.update("news", "ready", screen)
        packets = list(frames(state))
        self.assertEqual(bytes.fromhex("".join(p[5:] for p in packets[1:-1])).decode(), screen)

    async def test_linkedin_uses_topic_without_displaying_it_in_progress(self):
        for topic in ("AI in India", "செயற்கை நுண்ணறிவு", "AI மற்றும் கல்வி"):
            def check_screen():
                state = panel.current
                self.assertNotIn(topic, state["research"]["text"])
                lines = list(frames(state))
                preview = bytes.fromhex("".join(line[5:] for line in lines[1:-1])).decode()
                self.assertEqual(preview, state["research"]["text"])

            async def search(query, news):
                self.assertEqual(query, topic)
                self.assertEqual(panel.current["research"]["text"], "Searching the web for the provided topic...")
                check_screen()
                return [{"title": "Example"}]

            async def compose(*args):
                self.assertEqual(panel.current["research"]["text"], "Writing your LinkedIn post...")
                check_screen()
                raise ValueError()

            with patch.object(research, "search", search), patch.object(research, "compose", compose):
                state, _ = await research.run("linkedin", topic)
                self.assertEqual(state["research"]["status"], "error")
                check_screen()

    def test_emoji_limits(self):
        body = "Voice technology.\n\nAI helps developers.\n\nTeam collaboration.\n\n#VoiceAI"
        for icons in ("", "🎙️", "👩🏽‍💻🇮🇳", "🌍🎙️👩🏽‍💻", "🤖💡📌☁️🔎💬🌍🚀"):
            draft = research.prepare_post(icons + body, "Voice AI")
            self.assertEqual(emoji.emoji_count(draft), min(6, max(3, emoji.emoji_count(icons))))
            self.assertTrue(draft.endswith("#VoiceAI"))
            self.assertEqual(research.prepare_post(draft, "Voice AI"), draft)
        self.assertIn("🎙️", research.prepare_post(body, "Voice AI"))
        for size in (1499, 1800):
            draft = research.prepare_post(("A full sentence. " * 120)[:size] + "\n\n#AI", "AI")
            self.assertLessEqual(len(draft), 1500)
            self.assertEqual(emoji.emoji_count(draft), 3)
            self.assertTrue(draft.endswith("#AI"))

    def test_long_post_and_publish_states(self):
        text = "Hook.\n\n" + ("A complete paragraph. " * 9 + "\n\n") * 10 + "Conclusion.\n\n#AI #Voice"
        fitted = research.fit_post(text)
        self.assertTrue(1200 <= len(fitted) <= 1500)
        self.assertTrue(fitted.startswith("Hook."))
        self.assertTrue(fitted.endswith("Conclusion.\n\n#AI #Voice"))
        for status, mode in (("draft", 1), ("posting", 2), ("published", 3), ("error", 3)):
            state = research.update("linkedin", status, "A" * 1500)
            lines = list(frames(state))
            self.assertTrue(lines[0].startswith(f"BRIEF 92 {mode} "))
            self.assertEqual(bytes.fromhex("".join(line[5:] for line in lines[1:-1])), b"A"*1500)
            self.assertTrue(all(len(line)+1 <= 64 for line in lines))

    async def test_news_audio_retry(self):
        def clip(seconds):
            data = io.BytesIO()
            with wave.open(data, "wb") as out:
                out.setparams((1, 2, 16000, 0, "NONE", ""))
                out.writeframes(bytes(32000 * seconds))
            return base64.b64encode(data.getvalue()).decode()

        valid = clip(19)
        with patch.object(research.voice, "speak", side_effect=[clip(31), valid]) as speak, \
             patch.object(research, "compact_summary", return_value="Two shorter sentences. Still informative."):
            result = await speaker.respond("news", "en-IN", "Full original bulletin", None, None)
            self.assertEqual(result["audio_base64"], valid)
            speak.assert_awaited_with("Two shorter sentences. Still informative.", "en-IN")
        with patch.object(research.voice, "speak", side_effect=[TimeoutError(), valid]):
            result = await speaker.respond("news", "en-IN", "A short briefing.", None, None)
            self.assertEqual(result["audio_base64"], valid)
        with patch.object(research.voice, "speak", side_effect=TimeoutError()), \
             patch.object(speaker, "recovery") as recover:
            await speaker.respond("news", "en-IN", "A short briefing.", None, None)
            recover.assert_called_once_with("news", "en-IN", "offline")

    def test_long_news_usb(self):
        text = "News report.\n" * 50
        lines = list(frames(dict(page=91, event="a"*16, research=dict(status="ready", text=text))))
        self.assertTrue(all(len(line.encode()) + 1 <= 64 for line in lines))
        self.assertEqual(bytes.fromhex("".join(line[5:] for line in lines[1:-1])).decode(), text)
        self.assertEqual(lines[-1], "DISPLAY")

    def setUp(self):
        self.enterContext(patch.dict(panel.current))
        self.enterContext(patch.object(research, "credential", return_value="mock"))
        self.client = TestClient(app)

    async def test_approval(self):
        with patch.object(research, "publish", return_value=True) as publish:
            state = research.update("linkedin", "draft", "Exact copy")
            self.assertIn("BRIEF 92 1", next(frames(state)))
            path = "/linkedin/decision"
            body = dict(event=state["event"], action="discard")
            self.assertEqual(self.client.post(path, json=body).status_code, 200)
            body["action"] = "approve"
            self.assertEqual(self.client.post(path, json=body).status_code, 409)
            publish.assert_not_called()
            draft = research.prepare_post("Voice AI.\n\nResearch.\n\nTeamwork.", "Voice AI")
            body["event"] = research.update("linkedin", "draft", draft)["event"]
            self.assertEqual(self.client.post(path, json=body).json()["research"]["status"], "published")
            self.assertEqual(self.client.post(path, json=body).status_code, 409)
            publish.assert_awaited_once_with(draft, "mock")

    async def test_providers(self):
        import httpx
        for tab, host, status in [("linkedin","api.firecrawl.dev","draft"),("news","api.tavily.com","ready")]:
            article = dict(url="https://example.org", title="Example", content="News", description="Web")
            response = httpx.Response(200, request=httpx.Request("POST","https://example.org"),
                                      json={"results":[article], "data":{"web":[article]}})
            long_post = ("Spoken requests now become reviewed drafts.\n\n"
                         + "ActionOS turns one sentence into a grounded, publishable post. " * 8
                         + "\n\n#VoiceAI #BuildInPublic")
            with patch("httpx.AsyncClient.post", return_value=response) as post, patch.object(
                    research.voice,"sarvam",return_value={"choices":[{"message":{"content":
                    '[1] Detailed account of events.\nSUMMARY: A concise summary. More details.' if tab=="news" else long_post}}]}) as sarvam:
                state, answer = await research.run(tab,"Space")
                self.assertIn("summary" if tab=="news" else "review",answer)
                self.assertEqual(state["research"]["status"],status)
                self.assertIn(host,post.await_args.args[0])
                self.assertEqual(post.await_args.kwargs["json"]["query"],"Space")
                self.assertEqual(sarvam.await_args.kwargs["json"]["max_tokens"],
                                 512 if tab=="news" else 1024)
