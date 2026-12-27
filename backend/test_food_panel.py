import unittest
from unittest.mock import patch
from backend.src import food_panel, panel
from backend.panel_bridge import frames


class MenuTests(unittest.TestCase):
    def test_live_menu(self):
        data = {"results": [{"name": "Cafe", "eta": "12-18 mins", "items": [
            {"name": "Masala Dosa", "price": 99.5}, {"name": "Masala Dosa", "price": 99.5},
            {"name": "Private", "price": None}, {"name": "Free", "price": 0}]}]}
        with patch.dict(panel.current):
            event = panel.select("zomato")["event"]
            state = food_panel.finish(event, {"query": "Dosa", "results": data})
            self.assertEqual(list(frames(state)), ["MENU ready 1", "ITEM 9950|Masala Dosa|Cafe|12-18 mins", "END"])

    def test_restaurant_rating(self):
        restaurant = {"name": "Cafe" * 15, "eta": "20 mins",
                      "items": [{"name": "Dosa", "price": 100}]}
        for value, prefix in [(4.3, "4.3/5  "), ("5", "5.0/5  "), ("NEW", ""), (0, ""), (5.1, "")]:
            restaurant["rating"] = value
            items = food_panel.choices({"results": [restaurant]})
            row = list(frames({"food": {"items": items, "status": "ready"}}))[1]
            self.assertEqual(row.split("|")[2:], [(prefix + restaurant["name"])[:44], "20 mins"])

    def test_late_result(self):
        with patch.dict(panel.current):
            event = panel.select("zomato")["event"]
            panel.select("home")
            self.assertIsNone(food_panel.finish(event, error="unavailable"))
            self.assertNotIn("food", panel.current)

    def test_frame_bound(self):
        item = {"dish":"idli|\n"*20,"store":"S"*80,"paise":10000,"eta":"20 mins"}
        frame = list(frames({"food":{"items":[item],"status":"ready"}}))[1]
        self.assertLess(len(frame),160)
        self.assertNotIn("\n",frame)
        self.assertEqual(frame.count("|"),3)


    def test_specific_biryani_before_truncation(self):
        items = [{"name": f"Chicken Biryani {i}", "price": 99} for i in range(25)]
        items.extend([{"name": "Mutton curry", "price": 125},
                      {"name": "Boneless Mutton Biriyani", "price": 300}])
        data = {"results": [{"name": "Cafe", "items": items}]}
        matches = food_panel.choices(data, "Mutton Biryani")
        self.assertEqual([row["dish"] for row in matches], ["Boneless Mutton Biriyani"])
