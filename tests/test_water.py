"""
Tests for water.py: turning FEMA's flood zones and the wetland map into a verdict (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import water  # noqa: E402

OUTSIDE = {"FLD_ZONE": "X", "SFHA_TF": "F"}


class FloodVerdict(unittest.TestCase):
    def test_no_fema_map_is_not_mapped_rather_than_safe(self):
        self.assertEqual(water.flood_verdict([]), "not mapped")

    def test_touching_the_one_percent_zone_names_its_zones(self):
        zones = [OUTSIDE, {"FLD_ZONE": "AE", "SFHA_TF": "T"}, {"FLD_ZONE": "A", "SFHA_TF": "T"}]
        self.assertEqual(water.flood_verdict(zones), "in flood zone A, AE")

    def test_an_unstudied_zone_is_not_called_outside(self):
        self.assertEqual(water.flood_verdict([OUTSIDE, {"FLD_ZONE": "D", "SFHA_TF": "F"}]), "not studied")
        self.assertEqual(water.flood_verdict([OUTSIDE]), "outside")


class Wetlands(unittest.TestCase):
    def test_each_kind_is_listed_once(self):
        found = {"zones": [OUTSIDE], "wetlands": [{"WETLAND_TYPE": "Riverine"}, {"WETLAND_TYPE": "Riverine"}]}
        self.assertEqual(water.summarize(found), {"flood_check": "outside", "wetlands": "Riverine"})
        self.assertEqual(water.summarize({"zones": [OUTSIDE], "wetlands": []})["wetlands"], "none mapped")


if __name__ == "__main__":
    unittest.main(verbosity=2)
