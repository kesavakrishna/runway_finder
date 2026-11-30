"""
Tests for claims.py: checking comparisons stated as data, with the real site table from tests/fixtures
and a fake model (no LLM).
Run from the project folder:
    python -m unittest discover tests -v
"""
import json
import os
import sys
import unittest

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import claims  # noqa: E402

SITES = pd.read_csv(os.path.join(ROOT, "tests", "fixtures", "sites_for_report.csv"))
TOP_FIVE = [1, 2, 3, 4, 5]


def extreme(col, end, rank, place=1, among=None):
    return {"kind": "extreme", "column": col, "end": end, "place": place, "rank": rank, "among": among}


class Checking(unittest.TestCase):
    def holds(self, claim):
        return claims.check(claim, SITES)[0]

    def test_extremes_over_all_sites(self):
        self.assertTrue(self.holds(extreme("nearest_turbine_m", "low", 14)))        # 1,006 m
        self.assertFalse(self.holds(extreme("nearest_turbine_m", "low", 1)))

    def test_a_place_and_a_group_are_fields_not_phrasings(self):
        # Each of these needed a new pattern in the text check ("second-smallest", "within the top five").
        self.assertTrue(self.holds(extreme("end_to_end_grade_pct", "low", 1, place=2)))     # 0.19%
        self.assertFalse(self.holds(extreme("end_to_end_grade_pct", "low", 1, place=1)))    # rank 3: 0.024%
        self.assertTrue(self.holds(extreme("nearest_turbine_m", "low", 1, among=TOP_FIVE)))
        self.assertFalse(self.holds(extreme("end_to_end_grade_pct", "high", 1, among=TOP_FIVE)))

    def test_the_answer_is_given_when_a_claim_is_false(self):
        _, truth = claims.check(extreme("end_to_end_grade_pct", "low", 1), SITES)
        self.assertEqual(truth, "rank 3 (0.024%)")

    def test_comparisons_and_ranges(self):
        steeper = {"kind": "compare", "column": "mean_slope_pct", "rank": 2, "relation": "higher",
                   "other_rank": 1}
        self.assertTrue(self.holds(steeper))                                         # 0.457% > 0.401%
        self.assertFalse(self.holds({**steeper, "relation": "lower"}))
        slopes = {"kind": "range", "column": "mean_slope_pct", "low": 0.401, "high": 0.619}
        self.assertTrue(self.holds(slopes))
        self.assertFalse(self.holds({**slopes, "low": 0.457}))

    def test_a_claim_the_code_cant_read_is_neither_true_nor_false(self):
        self.assertIsNone(self.holds(extreme("colour", "low", 1)))
        self.assertIsNone(self.holds(extreme("elevation_m", "low", 99)))            # no such site
        self.assertIsNone(self.holds({"kind": "compare", "column": "elevation_m", "rank": 1}))

    def test_the_json_is_found_inside_fences_and_garbage_is_nothing(self):
        self.assertEqual(claims.parse('```json\n[{"kind": "range"}]\n```'), [{"kind": "range"}])
        self.assertEqual(claims.parse("I could not do that."), [])


class Writing(unittest.TestCase):
    def test_only_true_claims_reach_the_writer(self):
        proposed = [extreme("nearest_turbine_m", "low", 14), extreme("nearest_turbine_m", "low", 1)]
        prompts = []

        def chat(messages, temperature=None):
            if "Reply with ONLY a JSON array" in messages[0]["content"]:
                return json.dumps(proposed)
            prompts.append(messages[1]["content"])
            return "## A section"
        text, results = claims.write_report(SITES, {}, "", chat=chat)
        self.assertEqual([holds for _, holds, _ in results], [True, False])
        self.assertTrue(all("Rank 14 is the closest to a turbine" in p for p in prompts))
        self.assertFalse(any("Rank 1 is the closest" in p for p in prompts))
        self.assertIn("1 false", claims.claims_section(results))


if __name__ == "__main__":
    unittest.main(verbosity=2)
