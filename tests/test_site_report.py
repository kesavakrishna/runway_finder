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

    def test_a_claim_is_judged_within_the_group_it_names(self):
        # All from real reports, written after the lessons asked the model to state its scope.
        self.assertEqual(self.check("Within the top five, rank 3 has the highest elevation (1,731.8 m)."), [])
        self.assertEqual(self.check("Among the five flattest sites (ranks 1-5), rank 1 has the closest "
                                    "turbine proximity at 2,970 m."), [])
        # Wrong even within its own group: among ranks 1-5 the highest grade is rank 4's 0.337%.
        wrong = "Among ranks 1-5, rank 1 has the highest end-to-end grade (0.19%)."
        self.assertEqual(len(self.check(wrong)), 1)

    def test_a_vaguely_named_group_is_skipped_not_guessed(self):
        self.assertEqual(self.check("All other sites range between 0.19% and 0.454%."), [])
        # From a bigger model's report: "their" means the 4 rough sites, and for them the range is right.
        self.assertEqual(self.check("Their slopes range from 2.27% (rank 3) to 3.84% (rank 10)."), [])

    def test_a_place_in_the_order_is_checked_as_that_place(self):
        # From a bigger model's report, all true: 0.19% is the 2nd-smallest grade, 9,648 m the 2nd farthest.
        self.assertEqual(self.check("It has the second-smallest end-to-end grade at 0.19%."), [])
        self.assertEqual(self.check("Rank 3 has the second-farthest turbine distance (9,648 m)."), [])
        self.assertEqual(self.check("Second closest turbine at 1,465 m."), [])
        # ...and a wrong place is still caught: 0.19% is not the third-smallest.
        self.assertEqual(len(self.check("It has the third-smallest end-to-end grade at 0.19%.")), 1)

    def test_llm_typography_is_read_like_plain_text(self):
        # From a bigger model's report: a non-breaking hyphen (U+2011) and a narrow space in "9 648" (U+202F).
        self.assertEqual(self.check("Rank 3 has the second‑greatest turbine separation (9,648 m)."), [])
        wrong = "Rank 3 has the farthest turbine distance (9 648 m)."      # rank 7's 9,961 m is farther
        self.assertEqual(len(self.check(wrong)), 1)

    def test_a_group_named_in_an_earlier_sentence_is_skipped(self):
        # From a real report: "the five" means the top five from the sentence before. Every range is right.
        text = ("Across the five, mean slope ranges from 0.401% to 0.491%, end-to-end grade from 0.024% to "
                "0.337%, and turbine distance from 2,970 m to 9,648 m.")
        self.assertEqual(self.check(text), [])

    def test_the_five_highest_ranked_sites_is_a_group(self):
        text = "The five highest-ranked sites show trade-offs: rank 1 sits closest to a turbine (2,970 m)."
        self.assertEqual(self.check(text), [])          # true within ranks 1-5

    def test_an_order_written_without_spaces_is_ranks_not_one_big_number(self):
        allowed = sr.allowed_numbers(SITES, SETTINGS)
        self.assertEqual(sr.unverified_numbers("From closest to farthest: ranks 14,10,9,15,1.", allowed), [])
        self.assertEqual(sr.unverified_numbers("Its 95th-percentile slope is 1.01%.", allowed), [])

    def test_a_rounded_number_that_says_so_passes_only_beside_a_real_value(self):
        def flagged(text):
            return [n for n, _ in sr.unverified_numbers(text, {9588.0, 1006.0})]
        self.assertEqual(flagged("up to over 9,500 meters"), [])           # real, and true of 9,588
        self.assertEqual(flagged("nearly 9,600 m, or about 1,000 m"), [])
        self.assertEqual(flagged("9,500 m"), ["9500"])                     # doesn't say it's rounded
        self.assertEqual(flagged("over 9,600 m"), ["9600"])                # 9,588 isn't over it
        self.assertEqual(flagged("over 5,000 m, about 9,587.5 m"), ["5000", "9587.5"])

    def test_the_5_in_a_column_name_is_not_a_value(self):
        # From real claims-first reports, both true: "5%" names the column, it isn't compared.
        self.assertEqual(self.check("Rank 9's roughest 5% of the ground (bare-earth) (0.98%) is lower than "
                                    "rank 10's (3.84%)."), [])
        self.assertEqual(self.check("Rank 1's roughest-5% ground slope (1.01%) is lower than rank 10's "
                                    "(3.84%)."), [])
        self.assertEqual(len(self.check("Rank 10's roughest 5% of the ground (3.84%) is lower than rank 9's "
                                        "(0.98%).")), 1)                     # still caught when backwards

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
        self.assertIn("flags as rough: 4 of 15 (ranks 3, 6, 10, 13)", facts)

    def test_soil_facts_name_the_wet_sites_and_the_ones_that_pass_both_checks(self):
        self.assertNotIn("floods", sr.ranking_facts(SITES))             # no soil columns, no soil facts
        soils = ["wet" if r in (4, 9) else "dry" for r in SITES["rank"]]
        facts = sr.ranking_facts(SITES.assign(soil_check=soils))
        self.assertIn("floods or ponds (wet): 2 of 15 (ranks 4, 9).", facts)
        self.assertIn("(flat and dry): 9 of 15 (ranks 1, 2, 5, 7, 8, 11, 12, 14, 15).", facts)

    def test_each_site_gets_its_own_line_of_check_results(self):         # the LLM mixed sites up without it
        soils = ["wet" if r == 4 else "dry" for r in SITES["rank"]]
        facts = sr.ranking_facts(SITES.assign(soil_check=soils))
        self.assertIn("  rank 4: ground: ", facts)
        self.assertIn("; soil: wet", facts.split("rank 4: ")[1].splitlines()[0])
        self.assertNotIn("each site's check results", sr.ranking_facts(SITES.drop(columns="ground_check")))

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
