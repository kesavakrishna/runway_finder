"""
Tests for validate.py's scoring, on small made-up maps (no downloads).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import validate as v  # noqa: E402
import windrunner_strip_finder as w  # noqa: E402

SIZE = 81                       # squares per side: room for a 600 m runway plus the screen's edge band
CENTER = SIZE // 2
EAST = np.array([1.0, 0.0])     # a runway pointing east-west
LENGTH_M = 600


def flat_grassland():
    """A flat 30 m grid of grassland, with rows going north to south like the real data."""
    xs = np.arange(SIZE) * 30.0
    ys = 3000.0 - np.arange(SIZE) * 30.0
    dem = np.full((SIZE, SIZE), 1000.0)
    landcover = np.full((SIZE, SIZE), 30)
    return dem, landcover, xs, ys


def score(dem, landcover, xs, ys):
    return v.score_runway(dem, landcover, xs, ys, xs[CENTER], ys[CENTER], EAST, LENGTH_M)


class Geometry(unittest.TestCase):
    def test_grid_angle_matches_the_screens_runway_direction(self):
        for angle in (0, 30, 105, 165):
            _, _, u = w.runway_ends(0, 0, angle)
            self.assertAlmostEqual(v.grid_angle(u), angle, places=6)

    def test_footprint_covers_the_runway_rectangle(self):
        _, _, xs, ys = flat_grassland()
        under = v.footprint_mask(xs, ys, xs[CENTER], ys[CENTER], EAST, 300, width_m=90)
        # 300 m long -> 11 square centers (-150 ... +150); 90 m wide -> 3 (-30, 0, +30)
        self.assertEqual(under.sum(), 11 * 3)


class Scoring(unittest.TestCase):
    def test_flat_grassland_is_accepted(self):
        result = score(*flat_grassland())
        self.assertTrue(result["found"])
        self.assertEqual(v.why_rejected(result), "")

    def test_a_ridge_across_the_runway_is_too_steep(self):
        dem, landcover, xs, ys = flat_grassland()
        dem[:, CENTER + 1:] += 10           # a 10 m step every nearby east-west strip has to cross
        result = score(dem, landcover, xs, ys)
        self.assertFalse(result["found"])
        self.assertIn("too steep", v.why_rejected(result))

    def test_buildings_across_the_runway_are_bad_land_cover(self):
        dem, landcover, xs, ys = flat_grassland()
        landcover[:, CENTER - 2:CENTER + 3] = 50     # a built-up band crossing the runway
        result = score(dem, landcover, xs, ys)
        self.assertFalse(result["found"])
        self.assertIn("built-up", v.why_rejected(result))

    def test_surface_groups(self):
        self.assertEqual(v.surface_group("ASPH-GRVL-F"), "paved")
        self.assertEqual(v.surface_group("TURF-DIRT-P"), "unpaved")
        self.assertEqual(v.surface_group(float("nan")), "unknown")


if __name__ == "__main__":
    unittest.main(verbosity=2)
