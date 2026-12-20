"""
Tests for the soil map the screen searches with. No internet needed: downloads are faked.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import place  # noqa: E402
import soil_map  # noqa: E402
import windrunner_strip_finder as w  # noqa: E402

SIZE = 101                  # squares on each side of the pretend map
STRIP_M = 900               # its stamp covers 31 x 3 = 93 squares, so 5% is 4 of them


def fits_with(wet, allow_wet_pct=5):
    """Where an east-west strip fits on flat grassland with this soil map."""
    flat, grass = np.zeros((SIZE, SIZE)), np.full((SIZE, SIZE), 30)
    settings = {**w.DEFAULT_SETTINGS, "strip_length_m": STRIP_M, "allow_wet_pct": allow_wet_pct}
    return w.strip_grids(flat, grass, settings, angles=[0], wet=wet)[1]


class WetGround(unittest.TestCase):
    def test_a_strip_avoids_a_river_bottom_unless_soil_is_ignored(self):
        wet = np.zeros((SIZE, SIZE), dtype=bool)
        wet[:, 40:60] = True                                         # a river crossing the middle
        self.assertFalse(fits_with(wet)[50, 50])
        self.assertTrue(fits_with(wet, allow_wet_pct=100)[50, 50])
        self.assertTrue(fits_with(None)[50, 50])                     # no soil map: soil is ignored

    def test_a_soil_line_drawn_slightly_off_is_tolerated(self):
        wet = np.zeros((SIZE, SIZE), dtype=bool)
        wet[50, 50:54] = True                                        # 4 of the strip's 93 squares
        self.assertTrue(fits_with(wet)[50, 50])
        wet[50, 54] = True                                           # 5 is 5.4%, over the limit
        self.assertFalse(fits_with(wet)[50, 50])

    def test_each_site_says_how_much_of_it_floods(self):
        xs, ys = np.arange(SIZE) * 30.0, np.arange(SIZE)[::-1] * 30.0
        wet = np.zeros((SIZE, SIZE), dtype=bool)
        wet[:, 50:] = True                                           # the east half of the map
        east_west = {"x": xs[50], "y": ys[40], "angle_deg": 0, "strip_length_m": STRIP_M}
        dry = {**east_west, "x": xs[20]}
        w.add_flood_soil([east_west, dry], wet, xs, ys)
        self.assertEqual(east_west["flood_soil_pct"], 51.6)          # 16 of its 31 columns
        self.assertEqual(dry["flood_soil_pct"], 0)


class WetSoils(unittest.TestCase):
    def test_which_soils_count_as_wet(self):
        table = pd.DataFrame([(1, "Weld silt loam, 0 to 3 percent slopes", "None"),
                              (2, "Haverson loam", "Occasional"), (3, "Some loam", "Rare"),
                              (4, "Playas", None), (5, None, None)], columns=soil_map.FLOODING_COLUMNS)
        self.assertEqual(soil_map.find_wet_ids(table).tolist(), [2, 4])

    def test_the_saved_map_is_reused_only_for_the_same_grid(self):
        xs, ys = np.arange(3) * 30.0, np.arange(2)[::-1] * 30.0
        ids = np.array([[1, 2, 1], [2, 2, 1]])
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(place, "path", lambda name: os.path.join(folder, name)), \
                mock.patch.object(soil_map, "wet_soil_ids", return_value=np.array([2])), \
                mock.patch.object(soil_map, "download_soil_ids", return_value=ids) as download:
            self.assertEqual(soil_map.load(xs, ys).tolist(), (ids == 2).tolist())
            soil_map.load(xs, ys)
            self.assertEqual(download.call_count, 1)
            soil_map.load(xs + 30, ys)
            self.assertEqual(download.call_count, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
