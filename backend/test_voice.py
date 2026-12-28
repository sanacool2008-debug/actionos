import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.src.main import app
from backend.src.providers import Intent

client = TestClient(app)
AUDIO = b"RIFF" + b"\x00" * 200
RESTAURANT = {"name": "Sree Baalaaji Bhavan", "rating": 4.4, "eta": "15–20 mins"}


@patch.dict("os.environ", SARVAM_API_KEY="test", ZOMATO_ACCESS_TOKEN="test")
@patch("backend.src.voice.sarvam", new_callable=AsyncMock)
@patch("backend.src.providers.demo", new_callable=AsyncMock)
@patch("backend.src.providers.zomato", new_callable=AsyncMock)
@patch("backend.src.providers.interpret", new_callable=AsyncMock)
class VoiceTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", APARNA_MEMORY_PATH=str(Path(folder) / "memory.db")))

    def planned(self, sarvam, intent):
        speech, audio = sarvam.side_effect
        plan = dict(tab="zomato", language=speech["language_code"], reply="திரையில் பாருங்கள்",
                    **intent.model_dump())
        translation = [{"translated_text": "1 இடம் கிடைச்சிருக்கு. ரேட்டிங் 4.4. 15 முதல் 20 நிமிடம்."}] if speech["language_code"] == "ta-IN" else []
        sarvam.side_effect = [speech, {"choices": [{"message": {"content": json.dumps(plan)}}]}, *translation, audio]

    def call(self, **params):
        return client.post("/voice", headers={"content-type": "audio/wav"},
                           content=AUDIO, params=params)

    def test_live_zomato_english(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "masala dosa", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        intent = Intent(query="Masala Dosa", vegetarian=False)
        self.planned(sarvam, intent)
        zomato.return_value = {"results": [RESTAURANT]}
        result = self.call()
        self.assertEqual(result.status_code, 200)
        body = result.json()
        self.assertEqual(body["query"], "Masala Dosa")
        self.assertIn("Sree Baalaaji Bhavan", body["answer"])
        self.assertIn("4.4", body["answer"])
        self.assertIn("15 to 20 minutes", body["answer"])
        self.assertEqual(zomato.await_args.kwargs["address_id"], None)
        demo.assert_not_called()

    def test_live_zomato_tamil(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "எனக்கு மசாலா தோசை வேண்டும்", "language_code": "ta-IN"},
                              {"audios": ["QUJD"]}]
        intent = Intent(query="Masala Dosa", vegetarian=True)
        self.planned(sarvam, intent)
        zomato.return_value = {"results": [RESTAURANT]}
        body = self.call().json()
        self.assertIn("கிடைச்சிருக்கு", body["answer"])
        self.assertIn("15 முதல் 20", body["answer"])

    def test_live_zomato_empty(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "pizza", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        intent = Intent(query="pizza", vegetarian=False)
        self.planned(sarvam, intent)
        zomato.return_value = {"results": []}
        body = self.call().json()
        self.assertIn("No nearby restaurants", body["answer"])

    def test_demo_provider_still_available(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "masala dosa", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        intent = Intent(query="Masala Dosa", vegetarian=False)
        self.planned(sarvam, intent)
        demo.return_value = ['{"items": [{"name": "Masala Dosa", "price_inr": 90}],'
                             ' "restaurant": "Sample Cafe"}']
        result = self.call(provider="demo")
        self.assertEqual(result.status_code, 200)
        self.assertIn("90 rupees", result.json()["answer"])
        zomato.assert_not_called()

    def test_missing_token(self, interpret, zomato, demo, sarvam):
        with patch.dict("os.environ", clear=False):
            import os
            sarvam.side_effect = [{"transcript": "masala dosa", "language_code": "en-IN"}, {}]
            self.planned(sarvam, Intent(query="masala dosa", vegetarian=False))
            del os.environ["ZOMATO_ACCESS_TOKEN"]
            result = self.call()
        self.assertEqual(result.status_code, 503)
        zomato.assert_not_called()

    def test_tanglish_translation(self, interpret, zomato, demo, sarvam):
        plan = dict(tab="chat", language="ta-IN", reply="என்ன சாப்பிடலாம்?",
                    english_reply="What shall we eat?")
        sarvam.side_effect = [{"transcript":"Enna saapidalama?", "language_code":"en-IN"},
                              {"choices":[{"message":{"content":json.dumps(plan)}}]},
                              {"translated_text":"என்ன சாப்பிடலாம் சொல்லுங்க?"}, {"audios":["QUJD"]}]
        body = self.call().json()
        self.assertEqual((body["language"], body["reply_language"]), ("en-IN", "ta-IN"))
        translation = sarvam.await_args_list[2].kwargs["json"]
        self.assertEqual(translation["mode"], "modern-colloquial")
        self.assertEqual(translation["source_language_code"], "en-IN")
        self.assertEqual(translation["target_language_code"], "ta-IN")
        self.assertEqual(sarvam.await_args.kwargs["json"]["text"], "என்ன சாப்பிடலாம் சொல்லுங்க?")
        self.assertEqual(sarvam.await_args.kwargs["json"]["target_language_code"], "ta-IN")

    def test_preserve_price(self, interpret, zomato, demo, sarvam):
        plan = dict(tab="chat", language="ta-IN", reply="65 ரூபாய்.", english_reply="65 rupees.")
        sarvam.side_effect = [{"transcript":"எவ்வளவு?", "language_code":"ta-IN"},
                              {"choices":[{"message":{"content":json.dumps(plan)}}]},
                              {"translated_text":"650 ரூபாய்."}, {"audios":["QUJD"]}]
        self.assertEqual(self.call().json()["answer"], plan["reply"])
