"""
Tests for roads.py: which mapped roads cross a strip (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import roads  # noqa: E402

# An east-west strip centered on (0, 0), 1830 m long and 90 m wide. angle_deg is on the map grid: 0 = east-west.
STRIP = (0, 0, 0, 1830)


def line(kind, *points):
    return kind, np.array(points, dtype=float)


class Crossing(unittest.TestCase):
    def test_a_road_across_the_strip_counts(self):
        self.assertEqual(roads.crossing(*STRIP, [line("track", (300, -40), (300, 40))]), ["track"])

    def test_a_road_beside_or_past_the_end_does_not(self):
        beside = line("primary", (-900, 50), (900, 50))
        past_the_end = line("track", (930, -40), (930, 40))
        self.assertEqual(roads.crossing(*STRIP, [beside, past_the_end]), [])


class RoadPoints(unittest.TestCase):
    class Flat:
        """A stand-in projection: longitude and latitude are already meters."""
        def transform(self, lon, lat):
            return np.array(lon, dtype=float), np.array(lat, dtype=float)

    def test_a_long_straight_road_gets_points_in_between(self):
        # Two corners far outside the strip, on either side: only the points in between land in it.
        road = {"kind": "unclassified", "lon": [0, 0], "lat": [-2000, 2000]}
        points = roads.road_points([road], self.Flat())
        self.assertEqual(roads.crossing(*STRIP, points), ["unclassified"])

    def test_a_road_only_planned_is_left_out(self):
        road = {"kind": "proposed", "lon": [0, 0], "lat": [-2000, 2000]}
        self.assertEqual(roads.road_points([road], self.Flat()), [])


class Overpass(unittest.TestCase):
    @staticmethod
    def reply(kind, body):
        r = mock.Mock(ok=True, headers={"content-type": kind})
        r.json.return_value = body
        return r

    def test_an_error_page_with_an_ok_status_is_not_data(self):
        busy = self.reply("text/html", None)
        good = self.reply("application/json", {"elements": ["a road"]})
        with mock.patch("requests.post", side_effect=[busy] * len(roads.OVERPASS_URLS) + [good]), mock.patch("time.sleep") as sleep:
            self.assertEqual(roads.overpass("query"), ["a road"])
        sleep.assert_called_once()                  # every server failed once, so it waited before trying again


if __name__ == "__main__":
    unittest.main(verbosity=2)
