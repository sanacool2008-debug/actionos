import base64
import io
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch, AsyncMock

from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from backend.src import vault, panel
from backend.src.connect import create_app


class ConnectTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(vault, "ROOT", Path(folder.name)))
        self.enterContext(patch.dict(os.environ, ACTIONOS_DEVICE_TOKEN="mock-device",
                                     ACTIONOS_VAULT_KEY=Fernet.generate_key().decode(),
                                     APARNA_MEMORY_PATH=str(Path(folder.name) / "memory.db")))
        self.enterContext(patch.dict(panel.current))
        self.client = TestClient(create_app("https://testserver", "12345678"),
                                 base_url="https://testserver", headers={"Origin": "https://testserver"})

    def test_pair_and_store(self):
        c = self.client
        self.assertEqual(c.get("/entries").status_code, 401)
        self.assertEqual(c.post("/pair", json="00000000").status_code, 403)
        self.assertEqual(c.post("/pair", json="12345678").status_code, 200)
        self.assertEqual(c.post("/entries", json={"name": "Sarvam", "token": "fake-secret"}).status_code, 200)
        self.assertEqual(vault.credential("SARVAM_API_KEY"), "fake-secret")
        self.assertNotIn(b"fake-secret", (vault.ROOT / "vault.sqlite3").read_bytes())
        item = {"kind": "mcp", "name": "News", "endpoint": "https://example.org/mcp", "token": "demo"}
        self.assertEqual(c.post("/entries", json=item).status_code, 200)
        self.assertNotIn("fake-secret", c.get("/entries").text)
        self.assertEqual(c.post("/entries", json=dict(item, endpoint="http://invalid")).status_code, 422)
        self.assertEqual(c.post("/entries", json=item, headers={"Origin": "https://other"}).status_code, 403)
        self.assertEqual(c.post("/entries", json={"action": "remove", "name": "News"}).status_code, 200)
        self.assertIsNone(vault.read("News"))
        c.post("/lock", json={})
        self.assertEqual(c.get("/entries").status_code, 401)

    def test_screens(self):
        for phrase, page in [("news",91),("LinkedIn post",92),("directions to Madurai",93),
                             ("order dosa",4),("Order \u092e\u0938\u093e\u0932\u093e \u0921\u094b\u0938\u093e",4),("cook rice",1),("recent activity",3),
                             ("show my shopping list",2),("setup",94),("go home",0)]:
            self.assertEqual(panel.route(phrase)["page"], page)
        self.assertIsNone(panel.route("approve this payment"))

    @patch("backend.src.voice.sarvam", new_callable=AsyncMock)
    @patch("backend.src.research.search", return_value=[dict(title="Report", excerpt="Brief", url="https://example.org")])
    def test_speaker(self, search, sarvam):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(bytes(32000 * 20))
        encoded = base64.b64encode(buf.getvalue()).decode()
        payload = {"audio_base64": encoded, "confirmed": True}
        self.assertEqual(self.client.post("/voice/audio",json=payload).status_code,401)
        sarvam.side_effect = [{"transcript":"what happened today","language_code":"en-IN"},
            {"choices":[{"message":{"content":'{"tab":"news","reply":"Let us catch up on the news.","language":"en-IN"}'}}]},
            {"choices":[{"message":{"content":'[1] Detailed news report.\nSUMMARY: Short briefing. More details.'}}]},
            {"audios":[encoded]}]
        r = self.client.post("/voice/audio", json=payload,headers={"Authorization":"Bearer mock-device"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["audio_base64"],encoded)
        self.assertEqual(panel.current["page"],91)
        self.assertEqual(r.json()["spoken_response"], "Short briefing. More details.")
        self.assertEqual(panel.current["research"]["text"], "1. Detailed news report.")
        self.assertEqual(sarvam.await_args.kwargs['json']['text'], "Short briefing. More details.")
        self.assertEqual(sarvam.await_args.kwargs['json']['model'], 'bulbul:v4-flash')
        self.assertEqual(sarvam.await_args.kwargs['json']['speaker'], 'aparna_en_companion')
        self.assertEqual(sarvam.await_args.kwargs['json']['pace'], 1)
        self.assertEqual(sarvam.await_args.kwargs["json"]["speech_sample_rate"],16000)


    @patch("backend.src.speaker.lookup", new_callable=AsyncMock)
    @patch("backend.src.voice.sarvam", new_callable=AsyncMock)
    def test_food_speaker(self, sarvam, lookup):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(bytes(32000))
        encoded = base64.b64encode(buf.getvalue()).decode()
        text = "Order mutton biryani"
        import json
        plan = dict(tab="zomato", query="Mutton Biryani", vegetarian=False, language="en-IN",
                    reply="Biryani today? Check the screen for options.")
        def request(content):
            sarvam.reset_mock()
            translation = [{"translated_text":"2 ஆப்ஷன். Kitchenல 130.50 ரூபாய்."}] if (
                plan["language"] == "ta-IN" and lookup.return_value["food"]["status"] == "ready") else []
            sarvam.side_effect = [{"transcript": text, "language_code": "en-IN"},
                                  {"choices": [{"message": {"content": content}}]}, *translation, {"audios": [encoded]}]
            return self.client.post("/voice/audio", json={"audio_base64": encoded},
                                    headers={"Authorization": "Bearer mock-device"})

        for language, reply in [("en-IN", plan["reply"]), ("ta-IN", "பிரியாணியா? ஸ்கிரீன்ல பாருங்க!")]:
            lookup.reset_mock()
            lookup.return_value = {"food": {"status": "ready", "items": [
                {"store": "Cafe", "dish": "Biryani", "paise": 19000},
                {"store": "Kitchen", "dish": "Mutton Biryani", "paise": 13050}]}}
            if language == "ta-IN":
                text = "மட்டன் பிரியாணி ஆர்டர் பண்ணுங்க"
            plan.update(language=language, reply=reply)
            response = request(json.dumps(plan))
            self.assertEqual(response.status_code, 200)
            spoken = response.json()["spoken_response"]
            self.assertNotEqual(spoken, reply)
            self.assertIn("Kitchen", spoken)
            self.assertIn("130.50", spoken)
            self.assertIn("2", spoken)
            self.assertEqual(sarvam.await_count, 4 if language == "ta-IN" else 3)
            tts = sarvam.await_args.kwargs["json"]
            self.assertEqual((tts["text"], tts["target_language_code"]), (spoken, language))
            lookup.assert_awaited_once_with(panel.current["event"], "Mutton Biryani", vegetarian=False)

        lookup.reset_mock()
        for status in ("unavailable", "empty", "checking"):
            (vault.ROOT / f"aparna-ta-IN-{status}.json").write_text(json.dumps(
                dict(spoken_response=status, audio_base64=encoded)))
        for status in ("unavailable", "token", "empty"):
            lookup.return_value = {"food": {"status": status}}
            result = request(json.dumps(plan)).json()
            self.assertEqual(result["spoken_response"], "empty" if status == "empty" else "unavailable")
            self.assertEqual(result["audio_base64"], encoded)
        lookup.reset_mock()
        (vault.ROOT / "aparna-en-IN-unavailable.json").write_text(json.dumps(
            dict(spoken_response="Search failed", audio_base64=encoded)))
        lookup.return_value = {"food": {"status": "unavailable"}}
        text = "Order mutton biryani"
        self.assertEqual(request("bad JSON").json()["audio_base64"], encoded)
        lookup.assert_awaited_once_with(panel.current["event"], text, interpreted=True)
