import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.src.main import app
from backend.src.providers import Intent

client = TestClient(app)


@patch.dict("os.environ", SARVAM_API_KEY="test", SWIGGY_ACCESS_TOKEN="test",
            ZOMATO_ACCESS_TOKEN="test")
@patch("backend.src.providers.interpret")
@patch("backend.src.providers.swiggy")
@patch("backend.src.providers.zomato")
class Tests(unittest.TestCase):
    def test_masala_dosai(self, zomato, search, interpret):
        zomato.return_value = {"results": []}
        result = client.post("/food/search", json={"provider": "zomato", "text": "Masala Dosai"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(zomato.await_args.args[0].query, "Masala Dosa")

    def test_address_without_coordinates(self, zomato, search, interpret):
        zomato.return_value = []
        response = client.post("/food/search", json=dict(provider="zomato", text="dosa", address_id=234))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(zomato.await_args.kwargs["address_id"], "234")

    def test_direct(self, zomato, search, interpret):
        search.return_value = ["dish"]
        result = client.post("/food/search", json=dict(
            text="dosa", latitude=12.9763, longitude=77.5929, vegetarian=True, provider="swiggy"))
        self.assertEqual(result.json()["results"], ["dish"])
        interpret.assert_not_called()

    def test_zomato(self, zomato, search, interpret):
        zomato.return_value = ["restaurant"]
        result = client.post("/food/search", json=dict(
            text="dosa", latitude=12.9763, longitude=77.5929, provider="zomato"))
        self.assertEqual(result.json()["results"], ["restaurant"])
        self.assertEqual(result.json()["provider"], "zomato")
        search.assert_not_called()

    def test_zomato_missing_token(self, zomato, search, interpret):
        with patch.dict("os.environ", clear=False):
            import os
            del os.environ["ZOMATO_ACCESS_TOKEN"]
            result = client.post("/food/search", json=dict(
                text="dosa", latitude=12.9763, longitude=77.5929, provider="zomato"))
        self.assertEqual(result.status_code, 503)
        zomato.assert_not_called()

    def test_transcript(self, zomato, search, interpret):
        interpret.return_value = Intent(query="dosa", vegetarian=False)
        search.return_value = {"items": []}
        result = client.post("/tasks", json=dict(
            text="get me dosa", latitude=12.9763, longitude=77.5929, vegetarian=True, provider="swiggy"))
        self.assertEqual(result.json()["tab"], "Main")
        self.assertTrue(search.call_args.args[0].vegetarian)

    def test_clarify(self, zomato, search, interpret):
        interpret.return_value = Intent(query="", vegetarian=False)
        result = client.post("/tasks", json=dict(
            text="hello", latitude=12.9763, longitude=77.5929, provider="swiggy"))
        self.assertEqual(result.json()["type"], "clarification")
        search.assert_not_called()

    def test_error(self, zomato, search, interpret):
        search.side_effect = RuntimeError("private")
        result = client.post("/food/search", json=dict(
            text="dosa", latitude=12.9763, longitude=77.5929, provider="swiggy"))
        self.assertEqual(result.status_code, 502)
        self.assertNotIn("private", result.text)
