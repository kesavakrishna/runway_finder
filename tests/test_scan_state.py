"""
Tests for scan_state.py: which areas it loads and how it merges them. No internet: the turbines and sites
are made up. Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import place  # noqa: E402
import scan_state as ss  # noqa: E402


def site(lon, lat, slope):
    return {"rank": 1, "lon": lon, "lat": lat, "mean_slope_pct": slope, "nearest_turbine_m": 9000}


def fails_for_2(job):
    """Runs in another process, so it has to be a plain function of this module."""
    if job == 2:
        raise OSError("no internet")
    return job * 10


class Cover(unittest.TestCase):
    def test_every_turbines_whole_surroundings_are_on_one_map(self):
        rng = np.random.default_rng(0)
        for south, north in ((26, 30), (37, 41), (45, 49)):                   # Texas to the Canadian border
            lon, lat = rng.uniform(-104, -100, 300), rng.uniform(south, north, 300)
            boxes = [place.bbox_around(*center) for center in ss.cover(lon, lat)]
            for x, y in zip(lon, lat):
                far_lat = ss.w.MAX_DIST_TO_TURBINE_M / 1000 / place.KM_PER_DEGREE
                far_lon = far_lat / np.cos(np.radians(y))
                self.assertTrue(any(b[0] <= x - far_lon and x + far_lon <= b[2] and
                                    b[1] <= y - far_lat and y + far_lat <= b[3] for b in boxes))

    def test_one_wind_farm_needs_one_area(self):
        lon, lat = np.array([-103.0, -102.9, -102.95]), np.array([39.0, 39.05, 39.1])
        self.assertEqual(len(ss.cover(lon, lat)), 1)


class Merge(unittest.TestCase):
    TURBINE = np.array([-103.0]), np.array([39.0]), np.array(["CO"])

    def test_the_flattest_site_wins_and_copies_from_overlapping_areas_go(self):
        sites = [site(-103.00, 39.03, 0.6), site(-103.00, 39.031, 0.4), site(-103.07, 39.00, 0.5)]
        kept = ss.merge(sites, *self.TURBINE)
        self.assertEqual([(s["rank"], s["mean_slope_pct"]) for s in kept], [(1, 0.4), (2, 0.5)])
        self.assertAlmostEqual(kept[0]["nearest_turbine_m"], 3441, delta=5)       # measured again, not the 9,000

    def test_a_site_near_only_another_states_turbines_is_dropped(self):
        self.assertEqual(ss.merge([site(-103.3, 39.0, 0.4)], *self.TURBINE), [])          # 26 km away

    def test_a_site_just_under_the_minimum_clearance_is_dropped(self):
        self.assertEqual(ss.merge([site(-103.0, 39.0 + 0.992 / 111, 0.4)], *self.TURBINE), [])     # 992 m
        self.assertEqual(len(ss.merge([site(-103.0, 39.0 + 1.01 / 111, 0.4)], *self.TURBINE)), 1)

    def test_distances_are_right(self):
        # Limon to Denver airport is about 106 km by the great circle
        self.assertAlmostEqual(ss.km_between(-103.69, 39.26, [-104.67], [39.86])[0], 107.5, delta=1.5)


class Failures(unittest.TestCase):
    def test_an_area_that_fails_is_reported_and_the_rest_still_finish(self):
        done, failed = ss.run_areas(fails_for_2, [1, 2, 3])
        self.assertEqual(done, {0: 10, 2: 30})
        self.assertEqual(failed, [(1, "OSError: no internet")])

    def test_an_area_without_soil_or_wind_data_is_tried_again(self):
        replies = [({0: (["a"], []), 1: (["old"], ["winds"])}, []), ({0: (["new"], [])}, [])]
        with mock.patch.object(ss, "run_areas", side_effect=replies) as run:
            done, _ = ss.scan(["here", "there"])
        self.assertEqual(done, {0: (["a"], []), 1: (["new"], [])})
        self.assertEqual(run.call_args.args[1], ["there"])


class PerState(unittest.TestCase):
    def test_each_site_gets_its_nearest_turbines_state(self):
        turbines = np.array([-103.0, -101.0]), np.array([39.0, 39.0]), np.array(["CO", "KS"])
        kept = ss.merge([site(-103.0, 39.05, 0.4), site(-101.0, 39.05, 0.5)], *turbines)
        self.assertEqual([s["state"] for s in kept], ["CO", "KS"])

    def test_every_state_gets_checked_even_when_another_is_flatter(self):
        sites = [{"rank": r, "state": st} for r, st in enumerate(["TX", "TX", "TX", "KS", "TX", "KS"], 1)]
        self.assertEqual([s["rank"] for s in ss.to_check(sites, 2)], [1, 2])
        self.assertEqual([s["rank"] for s in ss.to_check(sites, 2, per_state=1)], [1, 2, 4])
        self.assertEqual([s["rank"] for s in ss.to_check(sites, 0, per_state=2)], [1, 2, 4, 6])


class Buildable(unittest.TestCase):
    @staticmethod
    def checked(rank, **bad):
        return {"rank": rank, **{column: min(good) for column, good in ss.GOOD.items()}, **bad}

    def test_fewest_problems_first_then_the_flattest_and_unchecked_sites_get_no_number(self):
        sites = [self.checked(1, soil_subgrade="poor", wetlands="Riverine"), self.checked(2, soil_subgrade="poor"),
                 self.checked(3), dict(self.checked(4), ground_check=None)]
        ss.rank_buildable(sites)
        self.assertEqual([s["build_rank"] for s in sites], [3, 2, 1, None])
        self.assertEqual(sites[0]["problems"], "soil_subgrade: poor; wetlands: Riverine")
        self.assertEqual(sites[2]["problems"], "")

    def test_no_data_counts_as_a_problem(self):
        self.assertEqual(ss.problems(self.checked(1, flood_check="not mapped")), ["flood_check: not mapped"])

    def test_one_hard_problem_ranks_below_two_easy_ones(self):
        wetland = self.checked(1, wetlands="Riverine")                                       # costs 3
        clay_unmapped = self.checked(2, soil_subgrade="poor", flood_check="not mapped")      # costs 1 + 1
        ss.rank_buildable([wetland, clay_unmapped])
        self.assertEqual([wetland["build_rank"], clay_unmapped["build_rank"]], [2, 1])
        self.assertEqual(clay_unmapped["problem_cost"], 2)

    def test_photos_only_count_when_the_model_found_something(self):
        self.assertEqual(ss.problems(self.checked(1, photo_check=None)), [])                 # not looked at
        self.assertEqual(ss.problems(self.checked(1, photo_check="no data")), [])
        self.assertEqual(ss.cost(self.checked(1, photo_check="line across the strip")), ss.COST["photo_check"])

    def test_a_recheck_only_checks_the_sites_without_checks(self):
        where = {"area_lat": 39.0, "area_lon": -103.0, "state": "CO"}
        sites = [{**self.checked(1), **where}, {"rank": 2, **where}]
        found = ({0: {2: {"ground_check": "flat"}}}, [])
        with mock.patch.object(ss, "run_areas", return_value=found) as run, mock.patch("builtins.print"):
            ss.check_best(sites, how_many=2)
        jobs = run.call_args[0][1]
        self.assertEqual([s["rank"] for _, area_sites in jobs for s in area_sites], [2])
        self.assertEqual((sites[0]["soil_check"], sites[1]["ground_check"]), ("dry", "flat"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
