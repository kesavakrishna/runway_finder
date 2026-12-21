"""
Tests for run_all.py: does it plan the right steps for each option? (Nothing is actually run.)
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import run_all  # noqa: E402


def names(steps):
    return [s["name"] for s in steps]


class Plan(unittest.TestCase):
    def test_everything_in_readme_order(self):
        steps, skipped = run_all.plan(use_llm=True)
        self.assertEqual(names(steps), ["GIS screen", "Ground check", "Soil check", "Road check", "Land check", "Airspace check", "Water check",
                                        "Site report (LLM)", "Agent tuner (LLM)", "Digital thread", "Surrogate model (ML)",
                                        "Validation", "Combined report"])
        self.assertEqual(skipped, [])

    def test_no_llm_skips_llm_steps_and_runs_the_thread_rules_only(self):
        steps, skipped = run_all.plan(use_llm=False)
        self.assertEqual(names(steps), ["GIS screen", "Ground check", "Soil check", "Road check", "Land check", "Airspace check", "Water check",
                                        "Digital thread", "Surrogate model (ML)", "Validation", "Combined report"])
        self.assertEqual([n for n, _ in skipped], ["Site report (LLM)", "Agent tuner (LLM)"])
        thread = steps[names(steps).index("Digital thread")]
        self.assertEqual(thread["args"], ["digital_thread.py", "--no-llm"])
        self.assertIsNone(thread["limit"])                 # rules-only takes seconds: no limit needed

    def test_another_place_runs_only_the_steps_that_work_anywhere(self):
        steps, skipped = run_all.plan(use_llm=True, run_tests=True, elsewhere=True)
        self.assertEqual(names(steps), ["GIS screen", "Ground check", "Soil check", "Road check", "Land check", "Airspace check", "Water check",
                                        "Site report (LLM)", "Digital thread", "Validation"])
        self.assertEqual(len(skipped), 3)

    def test_llm_steps_have_time_limits(self):
        steps, _ = run_all.plan(use_llm=True)
        limits = {s["name"]: s["limit"] for s in steps}
        self.assertIsNotNone(limits["Site report (LLM)"])
        self.assertIsNotNone(limits["Agent tuner (LLM)"])
        self.assertIsNone(limits["Surrogate model (ML)"])  # long but not network-bound: never cut off

    def test_skip_ml_and_tests_options(self):
        steps, skipped = run_all.plan(use_llm=True, skip_ml=True, run_tests=True)
        self.assertNotIn("Surrogate model (ML)", names(steps))
        self.assertEqual(names(steps)[-1], "Tests")
        self.assertIn(("Surrogate model (ML)", "--skip-ml"), skipped)

    def test_combined_report_runs_last_before_tests(self):
        for use_llm in (True, False):
            steps, _ = run_all.plan(use_llm=use_llm, run_tests=True)
            self.assertEqual(names(steps)[-2:], ["Combined report", "Tests"])

    def test_plan_does_not_change_the_step_list(self):
        run_all.plan(use_llm=False)                        # adds --no-llm to a copy, not the original
        thread = next(s for s in run_all.STEPS if s["name"] == "Digital thread")
        self.assertEqual(thread["args"], ["digital_thread.py"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
