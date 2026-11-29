"""
Tests for feedback_loop.py. The first class is the loop's promise: every sentence a reviewer ever flagged
(feedback.json) is re-checked on every test run, and one an existing check caught must stay caught.
The rest use a fake LLM and temporary files.
Run from the project folder:
    python -m unittest discover tests -v
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import change_log  # noqa: E402
import feedback_loop as fl  # noqa: E402
import site_report as sr  # noqa: E402

FEEDBACK = os.path.join(ROOT, fl.FEEDBACK_FILE)
SITES = pd.read_csv(os.path.join(ROOT, "tests", "fixtures", "sites_for_report.csv"))


def replying(reply):
    return lambda messages, temperature=None, thinking=True: reply


class EveryFlaggedMistakeStaysCaught(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(FEEDBACK), "no feedback.json yet")
    def test_mistakes_a_check_caught_are_still_caught(self):
        for entry in fl.read(FEEDBACK, "feedback"):
            was_caught = (entry["diagnosis"] or {}).get("caught_by")
            if was_caught:
                with self.subTest(entry["id"]):
                    self.assertEqual(fl.caught_by(entry), was_caught)


class Loop(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.feedback = os.path.join(folder, "feedback.json")
        self.lessons = os.path.join(folder, "lessons.json")
        self.log = os.path.join(folder, "change_log.jsonl")
        patcher = mock.patch.object(change_log, "LOG_FILE", self.log)     # never touch the real log
        patcher.start()
        self.addCleanup(patcher.stop)

    def flag(self, sentence):
        fl.add(sentence, "wrong", path=self.feedback, sites=SITES, settings={})

    def review(self, reply):
        report = os.path.join(os.path.dirname(self.feedback), "feedback_report.md")
        return fl.review(replying(reply), self.feedback, self.lessons, report)

    def test_a_mistake_a_check_catches_needs_no_lesson(self):
        self.flag("Rank 3 has the farthest turbine (9,648 m).")      # rank 7's 9,961 m is farther
        feedback, lessons = self.review("should not be asked")
        self.assertEqual(feedback[0]["diagnosis"]["caught_by"], ["comparison check"])
        self.assertEqual(lessons, [])

    def test_an_uncaught_mistake_gets_a_proposed_lesson_not_an_approved_one(self):
        self.flag("Rank 1 has relatively distant turbines.")
        reply = json.dumps({"category": "vague or unsupported claim", "explanation": "x",
                            "lesson": "Compare a site only against the sites named in the same sentence."})
        _, lessons = self.review(reply)
        self.assertEqual(lessons[0]["status"], "proposed")
        self.assertEqual(sr.approved_lessons(self.lessons), [])      # nothing reaches the prompt yet

    def test_approval_puts_the_lesson_in_the_prompt(self):
        self.flag("Rank 1 has relatively distant turbines.")
        self.review(json.dumps({"category": "wrong scope", "lesson": "Say which sites a comparison covers."}))
        fl.decide("L1", "approved", path=self.lessons)
        self.assertIn("Say which sites a comparison covers.", sr.lessons_section(self.lessons))

    def test_every_decision_is_logged(self):
        self.flag("Rank 1 has relatively distant turbines.")
        self.review(json.dumps({"category": "wrong scope", "lesson": "Say which sites a comparison covers."}))
        fl.decide("L1", "approved", path=self.lessons, by="a reviewer")
        log = change_log.entries(self.log)
        self.assertEqual([e["kind"] for e in log], ["feedback", "lesson proposed", "lesson approved"])
        self.assertEqual(log[-1]["by"], "a reviewer")
        self.assertIn("now follows", log[-1]["summary"])

    def test_the_harness_rejects_bad_lessons(self):
        cases = {"lesson contains numbers": {"category": "other", "lesson": "Rank 7 is at 9,961 m."},
                 "unknown category": {"category": "typo", "lesson": "Be careful."},
                 "longer than": {"category": "other", "lesson": "Be careful. " * 40}}
        for expected, reply in cases.items():
            with self.subTest(expected):
                self.setUp()
                self.flag("Rank 1 has relatively distant turbines.")
                feedback, lessons = self.review(json.dumps(reply))
                self.assertIn(expected, feedback[0]["diagnosis"]["note"])
                self.assertEqual(lessons, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
