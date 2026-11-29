"""
Tests for surrogate_model.py, on made-up data where the right answer is known.

Offline and fast: none of these run the GIS screen. Run from the project folder:
    python -m unittest discover tests -v

THE IDEA: to test a learning method, give it data whose pattern you chose yourself.
  - If the site count is secretly a simple function of strip length, a good model must learn it.
  - If the site count is pure random noise, an honest evaluation must say the model is useless.
Real simulation data can't tell you what the right answer is; made-up data can.
"""
import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import surrogate_model as sm  # noqa: E402


def made_up_runs(n, site_count, seed=0):
    """n evenly spread settings, with a site count we choose: site_count(settings table, rng)."""
    df = pd.DataFrame(sm.sample_settings(n, seed=seed))
    df["n_sites"] = site_count(df, np.random.default_rng(seed))
    return df


class SampleSettings(unittest.TestCase):
    def test_every_setting_stays_inside_its_range(self):
        for s in sm.sample_settings(50):
            for k, (lo, hi) in sm.BOUNDS.items():
                self.assertTrue(lo <= s[k] <= hi, f"{k}={s[k]} outside {lo}-{hi}")

    def test_latin_hypercube_uses_every_slice_once(self):
        # The defining property: cut each range into n equal slices; each slice holds exactly one run.
        n = 40
        df = pd.DataFrame(sm.sample_settings(n))
        for k, (lo, hi) in sm.BOUNDS.items():
            slices = np.floor((df[k] - lo) / (hi - lo) * n).clip(0, n - 1).astype(int)
            self.assertEqual(sorted(slices), list(range(n)), k)

    def test_same_seed_gives_same_design(self):
        self.assertEqual(sm.sample_settings(5, seed=3), sm.sample_settings(5, seed=3))


class Resume(unittest.TestCase):
    """An interrupted campaign must pick up where it stopped, and never mix two different designs."""

    def setUp(self):
        import tempfile
        self.path = os.path.join(tempfile.mkdtemp(), "runs.csv")
        self.design = sm.sample_settings(10)

    def save(self, settings, screen=None):
        screen = screen or {k: sm.w.DEFAULT_SETTINGS[k] for k in sm.SCREEN_SETTINGS}
        pd.DataFrame([{**s, **screen, "n_sites": 1} for s in settings]).to_csv(self.path, index=False)

    def test_no_file_means_nothing_done(self):
        self.assertEqual(sm.finished_runs(self.path, self.design), 0)

    def test_partial_campaign_resumes(self):
        self.save(self.design[:4])                   # stopped after 4 of 10 runs
        self.assertEqual(sm.finished_runs(self.path, self.design), 4)

    def test_runs_from_an_older_screen_are_not_reused(self):
        self.save(self.design[:4], screen={"smooth_squares": 1, "allow_rough_pct": 0})   # before the fix
        self.assertEqual(sm.finished_runs(self.path, self.design), 0)

    def test_runs_from_a_different_design_are_not_reused(self):
        self.save(sm.sample_settings(20)[:4])        # saved by --runs 20: different points
        self.assertEqual(sm.finished_runs(self.path, self.design), 0)


class CompareModels(unittest.TestCase):
    def test_learns_a_real_pattern(self):
        # Sites fall as the strip gets longer, plus a little noise: a learnable pattern.
        df = made_up_runs(120, lambda d, rng: np.round(40 - 0.015 * d["strip_length_m"] + rng.normal(0, 0.5, len(d))))
        scores, _ = sm.compare_models(df)
        self.assertGreater(scores["Random forest"]["r2"], 0.8)
        self.assertLess(abs(scores["Baseline (always predicts the average)"]["r2"]), 0.2)   # baseline ~ 0

    def test_honest_about_pure_noise(self):
        # Sites are random, unrelated to any setting: no model should look good on unseen runs.
        df = made_up_runs(120, lambda d, rng: rng.integers(0, 20, len(d)))
        scores, _ = sm.compare_models(df)
        self.assertLess(scores["Random forest"]["r2"], 0.2)

    def test_importance_finds_the_setting_that_matters(self):
        df = made_up_runs(120, lambda d, rng: np.round(40 - 0.015 * d["strip_length_m"] + rng.normal(0, 0.5, len(d))))
        ranked = sm.importance(df)
        self.assertEqual(ranked[0][0], "strip_length_m")


class Trend(unittest.TestCase):
    def test_trend_follows_a_known_model(self):
        # A fake "model" whose prediction is exactly 2 x strip length: the trend must be 2 x the grid.
        class TwiceLength:
            def predict(self, X):
                return 2 * X["strip_length_m"].to_numpy()
        X = pd.DataFrame(sm.sample_settings(10))
        grid, avg = sm.trend(TwiceLength(), X, "strip_length_m", n=5)
        np.testing.assert_allclose(avg, 2 * grid)
        self.assertEqual((grid[0], grid[-1]), sm.BOUNDS["strip_length_m"])



class FindingsWording(unittest.TestCase):
    """The report's words must follow its numbers: no "by far" when two settings are nearly tied."""

    def findings(self, top_drop, next_drop, small_miss, large_miss):
        scores = {"Random forest": {"r2": 0.8, "mae": 4.0}, "Linear regression": {"r2": 0.6, "mae": 6.0}}
        ranked = [("min_separation_m", top_drop, 0), ("max_slope_pct", next_drop, 0)]
        trends = {"min_separation_m": ([2000, 10000], [40.0, 10.0])}
        by_size = [("0-5", 30, small_miss), ("16+", 70, large_miss)]
        return "\n".join(sm.findings_section(scores, ranked, trends, by_size, "It is unbiased."))

    def test_a_near_tie_is_not_called_by_far(self):
        text = self.findings(1.83, 1.79, 4.7, 5.7)
        self.assertNotIn("by far", text)
        self.assertIn("closely followed by", text)
        self.assertIn("similar across sizes", text)

    def test_a_clear_winner_is_called_by_far(self):
        text = self.findings(2.0, 0.3, 2.0, 9.0)
        self.assertIn("matters most by far", text)
        self.assertIn("grows with the answer", text)

if __name__ == "__main__":
    unittest.main(verbosity=2)
