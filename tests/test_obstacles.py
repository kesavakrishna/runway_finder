"""
Tests for obstacles.py: reading the FAA file and turning power lines into points (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import obstacles  # noqa: E402

# Two real lines from the FAA file, plus a wind turbine that must be left out.
DOF = """\
08-071665 U US CO LIMON            39 05 06.80N 103 41 38.20W TOWER              1 00200 05700 N 4 D N 2014ANM01163OE A 2018024
08-023419 O US CO LIMON            39 15 43.84N 103 39 52.43W POLE               1 00076 05410 U 2 C U                A 2013200
08-099999 O US CO LIMON            39 15 00.00N 103 30 00.00W WINDMILL           1 00499 05900 R 4 D N 2016ANM00001OE C 2017001
"""


class Flat:
    """A stand-in projection: longitude and latitude are already meters."""
    def transform(self, lon, lat):
        import numpy as np
        return np.asarray(lon, dtype=float), np.asarray(lat, dtype=float)


class FaaFile(unittest.TestCase):
    def test_positions_and_heights_are_read_and_turbines_left_out(self):
        found = obstacles.read_dof(DOF)
        self.assertEqual([kind for *_, kind in found], ["TOWER", "POLE"])
        lon, lat, height, _ = found[0]
        self.assertAlmostEqual(lat, 39 + 5 / 60 + 6.8 / 3600)
        self.assertAlmostEqual(lon, -(103 + 41 / 60 + 38.2 / 3600))
        self.assertAlmostEqual(height, 200 * 0.3048)


class PowerLines(unittest.TestCase):
    def test_a_line_gets_a_point_every_30_m_at_its_height(self):
        x, y, h = obstacles.along_lines([{"height": 35, "lon": [0, 300], "lat": [0, 0]}], Flat())
        self.assertEqual(len(x), 11)
        self.assertEqual(set(h), {35})

    def test_missing_or_odd_heights_fall_back_to_a_typical_one(self):
        self.assertEqual(obstacles.line_height({"power": "line", "height": "42 m"}), 42)
        self.assertEqual(obstacles.line_height({"power": "line"}), obstacles.LINE_HEIGHT_M)
        self.assertEqual(obstacles.line_height({"power": "minor_line", "height": "tall"}),
                         obstacles.MINOR_LINE_HEIGHT_M)


if __name__ == "__main__":
    unittest.main(verbosity=2)
