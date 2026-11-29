"""
Tests for site_report.py's comparison check and ranking facts. No LLM: the report under test is a real
one the LLM wrote (saved in tests/fixtures/ with the site table it was written from), plus a few
made-up sentences.
Run from the project folder:
    python -m unittest discover tests -v
"""
import json
import os
import re
import sys
import threading
import unittest

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import site_report as sr  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
SITES = pd.read_csv(os.path.join(FIXTURES, "sites_for_report.csv"))
with open(os.path.join(FIXTURES, "run_settings_for_report.json")) as f:
    SETTINGS = json.load(f)


def real_report(name="site_report_with_mistakes.md"):
    """The LLM's text from a real run, without the checks that were appended under it."""
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return f.read().split("\n---\n")[0]


class RealReport(unittest.TestCase):
    """Real LLM reports whose numbers all exist in the data, but with comparisons that are wrong."""

    def test_flags_exactly_the_checkable_mistakes(self):
        flagged = [part for part, _ in sr.wrong_comparisons(real_report(), SITES)]
        self.assertEqual(len(flagged), 3)
        self.assertIn("1,465 m", flagged[0])                   # rank 14's 1,006 m is closer
        self.assertIn("lowest end-to-end grade", flagged[1])   # 0.19%, but rank 3 has 0.024%
        self.assertIn("lower elevations", flagged[2])          # 1,696 m and 1,686 m "lower" than 1,649 m

    def test_the_report_written_with_the_facts_has_one_mistake_left(self):
        text = real_report("site_report_after_facts.md")
        flagged = [part for part, _ in sr.wrong_comparisons(text, SITES)]
        self.assertEqual(flagged, ["most distant turbine (9,648 m"])   # rank 7's 9,961 m is farther

    def test_the_number_check_alone_missed_them(self):
        allowed = sr.allowed_numbers(SITES, SETTINGS)
        self.assertEqual(sr.unverified_numbers(real_report(), allowed), [])


class MadeUpSentences(unittest.TestCase):
    def check(self, text):
        return sr.wrong_comparisons(text, SITES)

    def test_a_true_comparison_passes(self):
        self.assertEqual(self.check("Rank 2 (0.457%) is steeper than rank 1 (0.401%)."), [])

    def test_a_backwards_comparison_is_flagged(self):
        self.assertEqual(len(self.check("Rank 1 (0.401%) is steeper than rank 2 (0.457%).")), 1)

    def test_only_numbers_with_the_same_unit_are_compared(self):
        # 2,970 m vs 0.457% would be nonsense to compare; only 0.401% vs 0.457% counts.
        self.assertEqual(self.check("Rank 1 (2,970 m away) is flatter (0.401%) than rank 2 (0.457%)."), [])

    def test_the_real_range_passes_and_a_partial_one_is_flagged(self):
        self.assertEqual(self.check("Mean slopes range from 0.401% to 0.619%."), [])
        self.assertEqual(len(self.check("Mean slopes range from 0.457% to 0.619%.")), 1)

    def test_a_true_extreme_passes_and_a_false_one_is_flagged(self):
        self.assertEqual(self.check("Rank 7 has the farthest turbine (9,961 m)."), [])
        self.assertEqual(len(self.check("Rank 3 has the farthest turbine (9,648 m).")), 1)

    def test_values_with_four_digits_are_read_whole(self):
        # From a real report, and true. It used to be read as "158" then "4 m", a false alarm.
        self.assertEqual(self.check("Rank 10 has the lowest elevation at 1584 m."), [])
        self.assertEqual(self.check("Rank 12 has the highest at 1769.7 m."), [])
        # ...and the same shape, when wrong, is now caught instead of read as "9.4 m" and skipped.
        self.assertEqual(len(self.check("Rank 1 has the highest at 1649.4 m.")), 1)

    def test_reading_out_an_order_is_not_an_extreme_claim(self):
        # From a real report: correct, but "largest" sits right before rank 3's (smallest) value.
        text = "End-to-end grades ordered from smallest to largest are ranks 3 (0.024%), 1, 8, 15 (0.602%)."
        self.assertEqual(self.check(text), [])

    def test_column_names_and_group_claims_are_not_extreme_claims(self):
        self.assertEqual(self.check("Rank 1: nearest turbine 2,970 m, flat ground check."), [])
        self.assertEqual(self.check("Rank 4 has the largest grade (0.337%) among the top four."), [])

    def test_numbers_outside_the_table_are_left_alone(self):
        self.assertEqual(self.check("The trade study ran from 1,500 m to 2,500 m."), [])


class RankingFacts(unittest.TestCase):
    def test_facts_answer_the_questions_the_llm_got_wrong(self):
        facts = sr.ranking_facts(SITES)
        self.assertIn("closest to a turbine is rank 14 (1006)", facts)
        self.assertIn("lowest is rank 10 (1584)", facts)
        self.assertIn("flags as rough: ranks 3, 6, 10, 13", facts)

    def test_each_call_writes_one_section_and_the_report_keeps_their_order(self):
        def chat(messages, temperature=None):
            # Reply with the heading this call was asked for, so the order of the result can be checked.
            return "## " + re.search(r"heading:\n## (.+)\n", messages[0]["content"]).group(1)
        text = sr.write_sections(SITES, SETTINGS, "", chat=chat)
        self.assertEqual(text, "\n\n".join(f"## {heading}" for heading, _ in sr.SECTIONS))

    def test_the_sections_are_written_at_the_same_time(self):
        # Every call waits here until all of them have arrived. Written one at a time, the first call
        # would wait alone until the timeout and the test would fail.
        everyone_here = threading.Barrier(len(sr.SECTIONS), timeout=10)

        def chat(messages, temperature=None):
            everyone_here.wait()
            return "## A section"
        sr.write_sections(SITES, SETTINGS, "", chat=chat)

    def test_a_section_refused_for_too_many_calls_is_written_again_alone(self):
        from openai import RateLimitError

        class TooMany(RateLimitError):
            def __init__(self):                      # skip the real constructor, which wants an HTTP response
                Exception.__init__(self, "429 too many requests")
        refused = []

        def chat(messages, temperature=None):
            if "## Summary" in messages[0]["content"] and not refused:
                refused.append(True)
                raise TooMany()
            return "## A section"
        text = sr.write_sections(SITES, SETTINGS, "", chat=chat)
        self.assertEqual(refused, [True])
        self.assertEqual(text.count("## A section"), len(sr.SECTIONS))      # nothing missing

    def test_a_section_written_without_thinking_is_marked(self):
        import llm
        from unittest import mock

        def chat(messages, temperature=None):
            llm._last.no_thinking = True        # as if llm.chat fell back to thinking off, in this thread
            return "## A section"
        with mock.patch.object(llm, "chat", chat):
            text = sr.write_sections(SITES, SETTINGS, "", chat=llm.chat)
        self.assertEqual(text.count(sr.NO_THINKING_NOTE), len(sr.SECTIONS))

    def test_facts_are_in_the_prompt(self):
        user = sr.build_messages(SITES, {}, "")[1]["content"]
        self.assertIn("Facts computed by the code", user)


if __name__ == "__main__":
    unittest.main(verbosity=2)
