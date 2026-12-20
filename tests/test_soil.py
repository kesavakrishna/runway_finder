"""
Tests for soil.py: turning the soils under a strip into one verdict (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import soil  # noqa: E402


def a_soil(area, name="Weld silt loam", drainage="Well drained", flooding="None", ponding_pct="0"):
    """One row as USDA sends it: every value is text, and missing ones are None."""
    return {"area": str(area), "name": name, "drainage": drainage, "flooding": flooding,
            "ponding_pct": ponding_pct}


CREEK_BED = {"name": "Sandy alluvial land", "drainage": "Well drained", "flooding": "Frequent"}
PLAYA = {"name": "Playas", "drainage": None, "flooding": None, "ponding_pct": None}
NO_ACCESS = {"name": "Area not surveyed", "drainage": None, "flooding": None, "ponding_pct": None}


class SoilVerdict(unittest.TestCase):
    def check(self, *soils):
        s = soil.summarize(list(soils))
        return s["soil_check"], s["soil_wet_pct"], s["soil_unsurveyed_pct"]

    def test_wet_soil_is_flagged_even_when_most_of_the_strip_is_dry(self):
        self.assertEqual(self.check(a_soil(55), a_soil(45, **CREEK_BED)), ("wet", 45, 0))
        self.assertEqual(self.check(a_soil(92), a_soil(8, **PLAYA)), ("wet", 8, 0))

    def test_a_sliver_or_a_rare_flood_is_not_flagged(self):
        self.assertEqual(self.check(a_soil(98), a_soil(2, **CREEK_BED)), ("dry", 2, 0))
        self.assertEqual(self.check(a_soil(100, flooding="Rare")), ("dry", 0, 0))
        self.assertEqual(self.check(a_soil(100, ponding_pct="9")), ("dry", 0, 0))      # only 9% of it ponds
        self.assertEqual(self.check(a_soil(100, ponding_pct="90")), ("wet", 100, 0))

    def test_land_nobody_surveyed_is_never_called_dry(self):
        self.assertEqual(self.check(a_soil(90), a_soil(10, **NO_ACCESS)), ("unsurveyed", 0, 10))
        self.assertEqual(self.check(), ("no data", None, None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
