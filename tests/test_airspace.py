"""
Tests for airspace.py: turning what the FAA lists at a strip into a verdict (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import airspace  # noqa: E402

NOTHING = {"airports": [], "controlled": [], "special": []}


class AirspaceVerdict(unittest.TestCase):
    def test_nothing_found_is_clear(self):
        self.assertEqual(airspace.summarize(NOTHING), {"airspace_notes": None, "airspace_check": "clear"})

    def test_every_problem_is_named_with_what_caused_it(self):
        found = {"airports": [{"IDENT": "LIC", "NAME": "Limon Muni"}],
                 "controlled": [{"CLASS": "D", "NAME": "PUEBLO CLASS D"}],
                 "special": [{"TYPE_CODE": "R", "NAME": "R-2601"}, {"TYPE_CODE": "R", "NAME": "R-2601"}]}
        self.assertEqual(airspace.summarize(found), {
            "airspace_notes": "LIC Limon Muni; class D: PUEBLO CLASS D; restricted: R-2601",
            "airspace_check": "near an airport, controlled airspace, special use airspace"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
