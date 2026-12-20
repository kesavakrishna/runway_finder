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

import windrunner_strip_finder as w  # noqa: E402


def fake_layers(bbox, height):
    """A coarse grid over bbox, in the shape load_layers() returns, with one height everywhere."""
    left, bottom, right, top = Transformer.from_crs(
        "EPSG:4326", w.UTM_CRS, always_xy=True).transform_bounds(*bbox)
    xs, ys = np.linspace(left, right, 20), np.linspace(top, bottom, 20)
    return np.full((20, 20), height), np.full((20, 20), 30), xs, ys


class MapCache(unittest.TestCase):
    def prepare_with_saved(self, saved_area):
        """prepare() with maps of saved_area on disk. Returns (its result, how many downloads it made)."""
        with tempfile.TemporaryDirectory() as folder:
            cache = os.path.join(folder, "layers.npz")
            dem, landcover, xs, ys = fake_layers(saved_area, height=1.0)
            np.savez_compressed(cache, dem=dem, landcover=landcover, xs=xs, ys=ys)
            with mock.patch.object(w, "load_layers", return_value=fake_layers(w.BBOX, height=2.0)) as download, \
                    mock.patch.object(w, "load_turbines", return_value=None), \
                    mock.patch.object(w, "load_winds", return_value=None):
                w.prepare(cache)                      # may replace the saved maps...
                prep = w.prepare(cache)               # ...and then must reuse them
            return prep, download.call_count

    def test_maps_of_the_same_area_are_reused(self):
        prep, downloads = self.prepare_with_saved(w.BBOX)
        self.assertEqual((downloads, prep["dem"][0, 0]), (0, 1.0))

    def test_maps_of_another_area_are_downloaded_again_once(self):
        other = [w.BBOX[0] - 1, w.BBOX[1], w.BBOX[2] - 1, w.BBOX[3]]
        prep, downloads = self.prepare_with_saved(other)
        self.assertEqual((downloads, prep["dem"][0, 0]), (1, 2.0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
