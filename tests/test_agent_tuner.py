"""
Tests for agent_tuner.py's guardrails: are the agent's allowed ranges really taken from the requirements?
Everything here is offline: a fake model replies, and a fake screen stands in for the GIS analysis.
Run from the project folder:
    python -m unittest discover tests -v
"""
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import agent_tuner as at  # noqa: E402
import digital_thread as dt  # noqa: E402

with open(os.path.join(ROOT, dt.MODEL_FILE)) as f:
    MODEL_TEXT = f.read()


class LimitsComeFromTheRequirements(unittest.TestCase):

    def test_the_repo_model_narrows_three_settings(self):
        limits, sources = at.requirement_limits(model=dt.parse_model(MODEL_TEXT))
        self.assertEqual(limits["max_slope_pct"], (0.8, 1.5))              # REQ-002: at most 1.5%
        self.assertEqual(limits["min_turbine_clearance_m"], (1000, 3000))  # REQ-005: at least 1,000 m (was 500)
        self.assertEqual(limits["max_dist_to_turbine_m"], (3000, 10000))   # REQ-006: at most 10 km (was 20)
        self.assertEqual(limits["min_separation_m"], at.BOUNDS["min_separation_m"])   # no requirement: unchanged
        self.assertTrue(sources["min_turbine_clearance_m"].startswith("REQ-005"))
        self.assertNotIn("min_separation_m", sources)

    def test_changing_a_requirement_changes_the_limits(self):
        # Tighten two requirements in the model text, one of them beyond the hand-typed range.
        text = (MODEL_TEXT.replace("site.distanceToNearestTurbineM >= 1000", "site.distanceToNearestTurbineM >= 5000")
                          .replace("strip.maxPointGradePct <= 1.5", "strip.maxPointGradePct <= 1.2"))
        limits, _ = at.requirement_limits(model=dt.parse_model(text))
        self.assertEqual(limits["max_slope_pct"], (0.8, 1.2))
        self.assertEqual(limits["min_turbine_clearance_m"], (5000, 5000))  # the requirement wins over BOUNDS

    def test_clamp_uses_the_requirement_limits(self):
        limits, _ = at.requirement_limits(model=dt.parse_model(MODEL_TEXT))
        current = {"max_slope_pct": 1.5, "min_separation_m": 5000, "max_dist_to_turbine_m": 10000,
                   "min_turbine_clearance_m": 1000}
        out, notes = at.clamp_settings({"min_turbine_clearance_m": 500}, current, limits)
        self.assertEqual(out["min_turbine_clearance_m"], 1000)
        self.assertEqual(notes, ["min_turbine_clearance_m: 500 is outside 1000-3000, clamped"])


class TheAgentStaysInside(unittest.TestCase):
    """Run tune() with a fake model that asks for settings the requirements forbid."""

    def test_every_trial_meets_the_requirement_limits(self):
        replies = iter([
            # Three forbidden values, plus one allowed change (separation) so the trial isn't a repeat of
            # the baseline once the forbidden values are clamped back to the requirement limits.
            json.dumps({"reasoning": "push everything", "settings": {
                "max_slope_pct": 2.0, "min_turbine_clearance_m": 500, "max_dist_to_turbine_m": 20000,
                "min_separation_m": 3000}}),
            json.dumps({"best_trial": 1, "why": "it has the most room"}),
        ])
        seen = []

        def fake_chat(messages, **kwargs):
            seen.append(messages[0]["content"])        # the system message, with the ranges filled in
            return next(replies)

        def fake_run(prep, settings):                  # a stand-in screen: no sites, just echoes the settings
            s = {**dt.w.DEFAULT_SETTINGS, **settings}
            return [], {"settings": s, "n_sites": 0, "skipped_for_blocked_approach": 0}, None

        with mock.patch.object(at.w, "run", fake_run):
            trials, final = at.tune(prep=None, rounds=1, chat=fake_chat)
        self.assertEqual(len(trials), 2)
        tried = trials[1]["settings"]
        self.assertEqual(tried["max_slope_pct"], 1.5)               # asked for 2.0
        self.assertEqual(tried["min_turbine_clearance_m"], 1000)    # asked for 500
        self.assertEqual(tried["max_dist_to_turbine_m"], 10000)     # asked for 20000
        self.assertIn("min_turbine_clearance_m (1000 to 3000)", seen[0])
        self.assertIn("REQ-005", seen[0])                           # the model is told where the limit comes from


if __name__ == "__main__":
    unittest.main(verbosity=2)
