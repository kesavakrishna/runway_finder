"""
Tests for land.py: turning the PAD-US areas under a strip into a verdict (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import land  # noqa: E402

NAMES = {"SLB": "State Land Board", "BLM": "Bureau of Land Management"}


class LandVerdict(unittest.TestCase):
    def test_a_strip_on_no_listed_land_is_private(self):
        self.assertEqual(land.summarize([], NAMES), {"land_managers": None, "land_check": "private"})

    def test_managers_are_named_in_words_and_listed_once(self):
        areas = [{"Mang_Type": "STAT", "Mang_Name": "SLB"}, {"Mang_Type": "STAT", "Mang_Name": "SLB"},
                 {"Mang_Type": "FED", "Mang_Name": "BLM"}]
        self.assertEqual(land.summarize(areas, NAMES),
                         {"land_managers": "Bureau of Land Management, State Land Board", "land_check": "federal, state"})

    def test_an_unknown_code_is_shown_as_it_is(self):
        self.assertEqual(land.summarize([{"Mang_Type": "XYZ", "Mang_Name": "ABC"}], NAMES)["land_check"], "XYZ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
