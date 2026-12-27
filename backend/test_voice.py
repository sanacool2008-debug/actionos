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
    def call(self, **params):
        return client.post("/voice", headers={"content-type": "audio/wav"},
                           content=AUDIO, params=params)

    def test_live_zomato_english(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "masala dosa", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        interpret.return_value = Intent(query="Masala Dosa", vegetarian=False)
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
        interpret.return_value = Intent(query="Masala Dosa", vegetarian=True)
        zomato.return_value = {"results": [RESTAURANT]}
        body = self.call().json()
        self.assertIn("உணவகங்கள்", body["answer"])
        self.assertIn("15 முதல் 20", body["answer"])

    def test_live_zomato_empty(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "pizza", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        interpret.return_value = Intent(query="pizza", vegetarian=False)
        zomato.return_value = {"results": []}
        body = self.call().json()
        self.assertIn("No nearby restaurants", body["answer"])

    def test_demo_provider_still_available(self, interpret, zomato, demo, sarvam):
        sarvam.side_effect = [{"transcript": "masala dosa", "language_code": "en-IN"},
                              {"audios": ["QUJD"]}]
        interpret.return_value = Intent(query="Masala Dosa", vegetarian=False)
        demo.return_value = ['{"items": [{"name": "Masala Dosa", "price_inr": 90}],'
                             ' "restaurant": "Sample Cafe"}']
        result = self.call(provider="demo")
        self.assertEqual(result.status_code, 200)
        self.assertIn("90 rupees", result.json()["answer"])
        zomato.assert_not_called()

    def test_missing_token(self, interpret, zomato, demo, sarvam):
        with patch.dict("os.environ", clear=False):
            import os
            sarvam.return_value = {"transcript": "masala dosa", "language_code": "en-IN"}
            del os.environ["ZOMATO_ACCESS_TOKEN"]
            result = self.call()
        self.assertEqual(result.status_code, 503)
        zomato.assert_not_called()
