"""
Tests for windrunner_strip_finder.py: saved maps are only reused for the area they cover (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import place  # noqa: E402
import windrunner_strip_finder as w  # noqa: E402


def fake_layers(bbox, height):
    """A coarse grid over bbox, in the shape load_layers() returns, with one height everywhere."""
    left, bottom, right, top = Transformer.from_crs(
        "EPSG:4326", place.UTM_CRS, always_xy=True).transform_bounds(*bbox)
    xs, ys = np.linspace(left, right, 20), np.linspace(top, bottom, 20)
    return np.full((20, 20), height), np.full((20, 20), 30), xs, ys


class MapCache(unittest.TestCase):
    def prepare_with_saved(self, saved_area):
        """prepare() with maps of saved_area on disk. Returns (its result, how many downloads it made)."""
        with tempfile.TemporaryDirectory() as folder:
            cache = os.path.join(folder, "layers.npz")
            dem, landcover, xs, ys = fake_layers(saved_area, height=1.0)
            np.savez_compressed(cache, dem=dem, landcover=landcover, xs=xs, ys=ys)
            with mock.patch.object(w, "load_layers", return_value=fake_layers(place.BBOX, height=2.0)) as download, \
                    mock.patch.object(w, "load_turbines", return_value=None), \
                    mock.patch.object(w, "load_winds", return_value=None), \
                    mock.patch.object(w, "load_soil_map", return_value=None), \
                    mock.patch.object(w, "load_obstacles", return_value=None):
                w.prepare(cache)                      # may replace the saved maps...
                prep = w.prepare(cache)               # ...and then must reuse them
            return prep, download.call_count

    def test_maps_of_the_same_area_are_reused(self):
        prep, downloads = self.prepare_with_saved(place.BBOX)
        self.assertEqual((downloads, prep["dem"][0, 0]), (0, 1.0))

    def test_maps_of_another_area_are_downloaded_again_once(self):
        left, bottom, right, top = place.BBOX
        other = [left - 1, bottom, right - 1, top]
        prep, downloads = self.prepare_with_saved(other)
        self.assertEqual((downloads, prep["dem"][0, 0]), (1, 2.0))


class ApproachObstacles(unittest.TestCase):
    """A flat 6 km square where a runway fits at the center only, with a turbine 2 km to the side."""
    N = 200

    def choose(self, obstacles):
        xs = np.arange(self.N) * 30.0
        ys = xs[::-1].copy()                                   # rows go south, like the real maps
        fits = np.zeros((self.N, self.N), dtype=bool)
        fits[100, 100] = True
        flat = np.zeros((self.N, self.N))
        turbine = (np.array([3000.0]), np.array([ys[100] + 2000]), np.array([150.0]))
        sites, _ = w.select_sites(fits, flat, flat + 0.1, xs, ys, flat, turbine, obstacles=obstacles)
        return sites

    def test_a_power_line_across_the_runway_blocks_it(self):
        x, y = 3000.0, float(np.arange(self.N)[::-1][100] * 30)
        line = (np.full(9, x + 500), y + np.arange(-120, 121, 30.0), np.full(9, 12.0))   # crosses the strip
        self.assertEqual(self.choose(line), [])

    def test_a_clear_approach_is_recorded_and_no_data_is_left_out(self):
        far_away = (np.array([90000.0]), np.array([90000.0]), np.array([300.0]))
        self.assertEqual(self.choose(far_away)[0]["obstacle_penetrations"], 0)
        self.assertNotIn("obstacle_penetrations", self.choose(None)[0])


class NoSites(unittest.TestCase):
    def test_an_empty_run_clears_the_old_sites(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(place, "path", lambda name: os.path.join(folder, name)), \
                mock.patch.object(w, "prepare", return_value={}), \
                mock.patch.object(w, "run", return_value=([], {"n_sites": 0}, None)):
            old = os.path.join(folder, "windrunner_candidates.csv")
            open(old, "w").close()
            with self.assertRaises(SystemExit):
                w.main()
            self.assertFalse(os.path.exists(old))


if __name__ == "__main__":
    unittest.main(verbosity=2)
