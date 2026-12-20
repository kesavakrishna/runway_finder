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

import aerial  # noqa: E402
import ground_check as gc  # noqa: E402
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


STRICT = v.OPTIONS["before"]             # every square <= 1.5%, no smoothing: the plain rule


def score(dem, landcover, xs, ys, settings=STRICT):
    """Check 1 on the made-up map. The strict rule by default, so each test changes one thing."""
    return v.score_runway(dem, landcover, xs, ys, xs[CENTER], ys[CENTER], EAST, LENGTH_M, settings=settings)


class Geometry(unittest.TestCase):
    def test_grid_angle_matches_the_screens_runway_direction(self):
        for angle in (0, 30, 105, 165):
            _, _, u = w.runway_ends(0, 0, angle)
            self.assertAlmostEqual(gc.grid_angle(u), angle, places=6)

    def test_footprint_covers_the_runway_rectangle(self):
        _, _, xs, ys = flat_grassland()
        under = gc.footprint_mask(xs, ys, xs[CENTER], ys[CENTER], EAST, 300, width_m=90)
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

    def test_a_narrow_rough_line_passes_only_with_an_allowance(self):
        dem, landcover, xs, ys = flat_grassland()
        dem[:, CENTER] += 1                 # a 1 m ridge line every nearby strip must cross
        self.assertFalse(score(dem, landcover, xs, ys)["found"])
        # It makes the 2 columns beside it steep: 6 of the strip's 60 squares, so 10% must be allowed.
        self.assertTrue(score(dem, landcover, xs, ys, {**STRICT, "allow_rough_pct": 10})["found"])

    def test_the_allowance_never_lets_a_runway_cross_buildings(self):
        dem, landcover, xs, ys = flat_grassland()
        landcover[:, CENTER] = 50           # a one-square-wide built-up line across the runway
        self.assertFalse(score(dem, landcover, xs, ys, {**STRICT, "allow_rough_pct": 5})["found"])

    def test_smoothing_hides_small_height_errors(self):
        dem, landcover, xs, ys = flat_grassland()
        dem += np.random.default_rng(0).normal(0, 0.5, dem.shape)    # random height errors of ~0.5 m
        self.assertFalse(score(dem, landcover, xs, ys)["found"])
        self.assertTrue(score(dem, landcover, xs, ys, {**STRICT, "smooth_squares": 3})["found"])

    def test_flatness_of_a_tilted_plane(self):
        dem, _, xs, ys = flat_grassland()
        dem += (xs - xs[0]) * 0.01          # rises 1 m every 100 m to the east: a 1% slope everywhere
        f = gc.flatness(dem, xs, ys, xs[CENTER], ys[CENTER], EAST, LENGTH_M)
        self.assertAlmostEqual(f["median_slope_pct"], 1.0, places=2)
        self.assertAlmostEqual(f["p95_slope_pct"], 1.0, places=2)
        self.assertAlmostEqual(f["end_to_end_pct"], 1.0, places=2)

    def test_a_pick_must_be_as_flat_as_a_typical_runway(self):
        ruler = {"median_slope_pct": 0.8, "p95_slope_pct": 2.0}
        self.assertTrue(gc.as_flat_as_runways({"median_slope_pct": 0.5, "p95_slope_pct": 1.5}, ruler))
        self.assertFalse(gc.as_flat_as_runways({"median_slope_pct": 0.5, "p95_slope_pct": 2.5}, ruler))
        self.assertFalse(gc.as_flat_as_runways({"median_slope_pct": 0.9, "p95_slope_pct": 1.5}, ruler))

    def test_ground_check_verdicts(self):
        flat = {"median_slope_pct": 0.5, "p95_slope_pct": 1.0}
        rough = {"median_slope_pct": 0.5, "p95_slope_pct": gc.RUNWAY_YARDSTICK["p95_slope_pct"] + 1}
        self.assertEqual(gc.verdict(flat), "flat")
        self.assertEqual(gc.verdict(rough), "rough")
        self.assertEqual(gc.verdict(None), "no data")

    def test_the_photo_outline_is_the_runway_rectangle(self):
        corners = np.array(aerial.runway_corners(0, 0, 0, 1830, width_m=90))    # angle 0 points east
        self.assertAlmostEqual(np.ptp(corners[:, 0]), 1830)       # east-west extent = the length
        self.assertAlmostEqual(np.ptp(corners[:, 1]), 90)         # north-south extent = the width

    def test_wind_coverage(self):
        import wind
        north_wind = (np.array([0.0, 0.0]), np.array([30.0, 30.0]))        # 30 knots from the north
        self.assertEqual(wind.coverage_pct(0, *north_wind), 100.0)       # along a north-south runway
        self.assertEqual(wind.coverage_pct(90, *north_wind), 0.0)        # straight across an east-west one
        calm_and_variable = (np.array([np.nan, np.nan]), np.array([0.0, 25.0]))
        self.assertEqual(wind.coverage_pct(0, *calm_and_variable), 50.0)  # calm counts; variable 25 kt doesn't

    def test_earthwork_is_zero_for_a_tilted_plane_and_counts_a_bump(self):
        dem, _, xs, ys = flat_grassland()
        dem += (xs - xs[0]) * 0.01                       # a perfectly even 1% tilt: nothing to move
        self.assertEqual(gc.flatness(dem, xs, ys, xs[CENTER], ys[CENTER], EAST, LENGTH_M)["earthwork_m3"], 0)
        dem[CENTER, CENTER] += 2.0                       # a 2 m mound on one 30 m square under the strip
        moved = gc.flatness(dem, xs, ys, xs[CENTER], ys[CENTER], EAST, LENGTH_M)["earthwork_m3"]
        self.assertTrue(1500 <= moved <= 3600)          # about 2 m x 900 m2 = 1,800 m3, plus the plane's tilt

    def test_surface_groups(self):
        self.assertEqual(v.surface_group("ASPH-GRVL-F"), "paved")
        self.assertEqual(v.surface_group("TURF-DIRT-P"), "unpaved")
        self.assertEqual(v.surface_group(float("nan")), "unknown")


class PlaceReport(unittest.TestCase):
    def test_the_fair_row_counts_only_runways_that_meet_the_rule(self):
        import validation_report as vr

        def runway(p95, accepted):
            option = {"found": False, "terrain_ok": accepted}
            return {"group": "paved", "flatness": {"p95_slope_pct": p95},
                    "options": {"before": option, "after": option}}
        steep, flat, missed = runway(3.0, False), runway(1.2, True), runway(1.4, False)
        no_data = {**steep, "flatness": None}
        fair_row = vr.check1_table([steep, flat, missed, no_data])[-1]
        self.assertTrue(fair_row.endswith("| 1/2 (50%) | 1/2 (50%) |"))


class RunwaySets(unittest.TestCase):
    def test_nearest_runways_come_first_and_none_is_far_east_or_west(self):
        from unittest import mock

        import pandas as pd
        airports = pd.DataFrame({"ident": ["NEAR", "FAR", "OTHER_ZONE", "CANADA"], "name": "x",
                                 "type": "small_airport", "iso_country": ["US", "US", "US", "CA"],
                                 "longitude_deg": [-95.0, -94.0, -90.0, -95.0]})
        runways = pd.DataFrame({"airport_ident": airports.ident, "closed": 0, "length_ft": 3000,
                                "le_latitude_deg": 41.6, "le_longitude_deg": airports.longitude_deg,
                                "he_latitude_deg": 41.61, "he_longitude_deg": airports.longitude_deg})
        with mock.patch.object(v, "cached_download", side_effect=lambda name: name), \
                mock.patch("pandas.read_csv", lambda name, **_: airports if "air" in name else runways):
            found = v.nearest_runways(41.6, -94.9)
        self.assertEqual(list(found.airport_ident), ["NEAR", "FAR"])

    def test_the_held_out_set_shares_no_runway_with_the_tuning_set(self):
        import tempfile
        from unittest import mock

        import pandas as pd
        # One airport in each place that matters: (ident, state, longitude)
        places = [("CO1", "US-CO", -103.0),   # eastern Colorado plains: tuning set
                  ("CO2", "US-CO", -105.0),   # Colorado mountains: neither
                  ("KS1", "US-KS", -101.5),   # western Kansas: held out
                  ("KS2", "US-KS", -99.0)]    # central Kansas, outside UTM 13's accurate band: neither
        airports = pd.DataFrame({"ident": [p[0] for p in places], "iso_region": [p[1] for p in places],
                                 "longitude_deg": [p[2] for p in places], "type": "small_airport",
                                 "name": "x"})
        runways = pd.DataFrame({"airport_ident": airports.ident, "closed": 0, "length_ft": 3000,
                                "le_latitude_deg": 39.0, "le_longitude_deg": -103.0,
                                "he_latitude_deg": 39.01, "he_longitude_deg": -103.0})
        with tempfile.TemporaryDirectory() as folder:
            airports.to_csv(os.path.join(folder, "airports.csv"), index=False)
            runways.to_csv(os.path.join(folder, "runways.csv"), index=False)
            with mock.patch.object(v.place, "SHARED_CACHE", folder):
                tuning = set(v.load_runways().airport_ident)
                held = set(v.load_runways(v.HELD_OUT_REGIONS, -180.0, v.HELD_OUT_EAST_EDGE_LON).airport_ident)
        self.assertEqual(tuning, {"CO1"})
        self.assertEqual(held, {"KS1"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
