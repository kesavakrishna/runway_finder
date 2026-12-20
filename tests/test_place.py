"""
Tests for place.py and the weather-station choice in wind.py (no internet).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import place  # noqa: E402
import wind  # noqa: E402

IOWA = (41.6, -94.9)


class Places(unittest.TestCase):
    def test_limon_is_the_default_and_keeps_its_files_in_the_project_folder(self):
        self.assertEqual((place.BBOX, place.UTM_CRS), ([-103.95, 39.05, -103.35, 39.45], "EPSG:32613"))
        self.assertEqual(place.path("windrunner_candidates.csv"), "windrunner_candidates.csv")

    def test_a_script_started_for_another_place_uses_its_area_projection_and_folder(self):
        code = "import place; print(place.UTM_CRS, place.FOLDER, *(round(v, 2) for v in place.BBOX))"
        env = {**os.environ, place.PLACE_ENV: "41.60,-94.90"}
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
        folder = os.path.join("places", "41.600_-94.900")
        self.assertEqual(out.stdout.split(), ["EPSG:32615", folder, "-95.21", "41.4", "-94.59", "41.8"])

    def test_bad_places_are_refused(self):
        for text in ("Iowa", "41.6", "-94.9,41.6", "64.8,-147.7", "nan,nan"):     # swapped; Alaska
            with self.assertRaises(ValueError, msg=text):
                place.parse(text)
        self.assertEqual(place.parse("41.60, -94.90"), IOWA)


def stations(*rows):
    columns = ["stid", "station_name", "lat", "lon", "begints", "endts", "iem_network"]
    return pd.DataFrame(rows, columns=columns)


NEAR = ("ADU", "Audubon", 41.70, -94.92, "1994-12-25 00:00", None, "IA_ASOS")
FAR = ("DSM", "Des Moines", 41.53, -93.66, "1936-01-01 00:00", None, "IA_ASOS")
CLOSED = ("OLD", "Closed", 41.60, -94.90, "1950-01-01 00:00", "2022-01-01 00:00", "IA_ASOS")
TOO_NEW = ("NEW", "New", 41.60, -94.90, "2023-05-01 00:00", None, "IA_ASOS")
ROAD_SENSOR = ("RWS", "Road sensor", 41.60, -94.90, "1990-01-01 00:00", None, "IA_RWIS")


class WeatherStation(unittest.TestCase):
    def test_nearest_open_airport_comes_first(self):
        found = wind.nearest_stations(stations(FAR, CLOSED, NEAR, TOO_NEW, ROAD_SENSOR), *IOWA)
        self.assertEqual([s["id"] for s in found], ["ADU", "DSM"])
        self.assertEqual(found[0]["km_away"], 11)

    def test_a_station_with_too_few_reports_is_skipped(self):
        reports = {"ADU": 500, "DSM": wind.MIN_REPORTS}
        csv = stations(NEAR, FAR).to_csv(index=False)
        with mock.patch.object(place, "CENTER", IOWA), \
                mock.patch.object(wind, "cached_text", return_value=csv), \
                mock.patch.object(wind, "station_winds", lambda sid: (None, np.zeros(reports[sid]))):
            wind.station.cache_clear()
            self.addCleanup(wind.station.cache_clear)
            self.assertEqual(wind.station()["id"], "DSM")


if __name__ == "__main__":
    unittest.main(verbosity=2)
