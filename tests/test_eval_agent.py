"""
Tests for eval_agent.py's scoring, with a fake agent (no LLM).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import eval_agent as ea  # noqa: E402

QUESTION = "If the clearance were 500 m, which requirement fails?"


def answered(text, tools, wrong=()):
    result = {"answer": text, "unverified_numbers": [], "wrong_comparisons": list(wrong), "calls": [{"tool": t} for t in tools]}
    return mock.patch.object(ea.ask_project, "ask", return_value=result)


class Scoring(unittest.TestCase):
    def test_naming_the_fact_is_not_enough_when_the_tool_was_skipped(self):
        # A real failure: the agent never ran the screen and wrongly said REQ-005 "still passes".
        with answered("REQ‑005 still passes.", ["requirements", "sites"]):
            run = ea.run_one(QUESTION, ["REQ-005"], "what_if")
        self.assertFalse(run["passed"])
        self.assertEqual(run["missing"], ["(never called what_if)"])    # the odd hyphen is not a miss

    def test_the_right_tool_and_the_fact_pass(self):
        with answered("The run fails REQ-005.", ["what_if"]):
            self.assertTrue(ea.run_one(QUESTION, ["REQ-005"], "what_if")["passed"])

    def test_a_right_fact_beside_a_false_claim_does_not_pass(self):
        # A real answer: 15 sites was right, "All sites passed the dry soil check" wasn't.
        with answered("The screen found 15 sites.", ["sites"], wrong=[("All sites passed", "ranks 6, 11")]):
            self.assertFalse(ea.run_one("How many sites?", ["15"])["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
