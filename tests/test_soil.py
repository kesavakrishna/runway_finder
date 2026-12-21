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


def a_soil(area, name="Weld silt loam", drainage="Well drained", flooding="None", ponding_pct="0", weak_pct="0",
           aashto="A-4"):
    """One row as USDA sends it: every value is text, and missing ones are None."""
    return {"area": str(area), "name": name, "drainage": drainage, "flooding": flooding,
            "ponding_pct": ponding_pct, "weak_pct": weak_pct, "aashto": aashto}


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


class SoilStrength(unittest.TestCase):
    def strength(self, *soils):
        s = soil.summarize(list(soils))
        return s["soil_strength"], s["soil_weak_pct"]

    def test_weak_soil_counts_by_its_share_of_the_mix_and_of_the_strip(self):
        # Half the strip is a soil mix that is 40% the weak kind: 20% of the strip is weak.
        self.assertEqual(self.strength(a_soil(50), a_soil(50, weak_pct="40")), ("weak", 20))
        self.assertEqual(self.strength(a_soil(90), a_soil(10, weak_pct="40")), ("firm", 4))

    def test_soil_nobody_rated_is_no_data_not_firm(self):
        self.assertEqual(self.strength(a_soil(100, weak_pct=None)), ("no data", None))


class Subgrade(unittest.TestCase):
    def subgrade(self, *soils):
        s = soil.summarize(list(soils))
        return s["soil_aashto"], s["soil_subgrade"]

    def test_the_class_under_most_of_the_strip_wins_even_split_over_several_soils(self):
        clay = [a_soil(30, aashto="A-7-6"), a_soil(30, aashto="A-7-6")]
        self.assertEqual(self.subgrade(a_soil(40, aashto="A-2-4"), *clay), ("A-7-6", "poor"))
        self.assertEqual(self.subgrade(a_soil(70, aashto="A-2-4"), *clay[:1]), ("A-2-4", "good"))

    def test_silt_is_fair_and_unrated_soil_is_no_data(self):
        self.assertEqual(self.subgrade(a_soil(100, aashto="A-4")), ("A-4", "fair"))
        self.assertEqual(self.subgrade(a_soil(100, aashto=None)), (None, "no data"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
