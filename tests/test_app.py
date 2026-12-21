"""
A headless test of app.py (Streamlit's own test runner, no browser): the app loads, every tab renders,
and breaking a requirement with a slider shows up in the requirements panel.
Needs the downloaded maps and the pipeline's outputs, so it's skipped on a fresh checkout.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

CREEK_BED = {"area": "1", "name": "Sandy alluvial land", "drainage": "Well drained", "flooding": "Frequent",
             "ponding_pct": "0"}
NEEDED = ["layers_cache.npz", "windrunner_candidates.csv", "validation_runways.csv", "site_report.md"]
HAS_OUTPUTS = all(os.path.exists(os.path.join(ROOT, f)) for f in NEEDED)


@unittest.skipUnless(HAS_OUTPUTS, "run run_all.py first")
class App(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.app = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=180)
        self.app.run()

    def panel(self):
        return [m.value for m in self.app.markdown if m.value.startswith("**REQ-")]

    def test_the_app_loads_with_every_requirement_checked(self):
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.panel()), 11)                      # the 11 modeled requirements
        self.assertTrue(all("FAIL" not in line for line in self.panel()))   # the defaults break nothing

    def test_dragging_clearance_below_1000_m_fails_req_005(self):
        self.app.slider(key="min_turbine_clearance_m").set_value(500).run()
        failing = [line for line in self.panel() if "FAIL" in line]
        self.assertEqual(len(failing), 1)
        self.assertIn("REQ-005", failing[0])

    def test_the_sites_still_show_when_the_wind_data_did_not_download(self):
        with mock.patch("windrunner_strip_finder.add_wind_coverage"):          # what a failed download leaves
            self.app.slider(key="min_turbine_clearance_m").set_value(950).run()
        self.assertFalse(self.app.exception)

    def test_ignoring_soil_fails_req_012(self):
        self.app.slider(key="allow_wet_pct").set_value(100).run()
        failing = [line for line in self.panel() if "FAIL" in line]
        self.assertEqual(len(failing), 1)
        self.assertIn("REQ-012", failing[0])

    def test_a_place_without_turbines_or_results_says_so_and_limon_comes_back(self):
        import place
        self.addCleanup(place.use)
        with mock.patch("place.find", return_value=(33.0, -87.0, "Nowhere, Alabama")), \
                mock.patch("windrunner_strip_finder.prepare", return_value={"turbines": None}):
            self.app.text_input(key="new_place").set_value("Nowhere, AL").run()
        self.assertFalse(self.app.exception)
        self.assertIn("no wind turbines around Nowhere, Alabama", self.app.warning[0].value)
        self.assertTrue(any('run_all.py --place "33.0,-87.0"' in i.value for i in self.app.info))
        self.app.selectbox(key="place").set_value(place.LIMON).run()
        self.assertEqual(len(self.panel()), 11)

    def test_the_check_button_fills_in_ground_soil_and_roads(self):
        button = next(b for b in self.app.button if b.label.startswith("Check the ground, soil, roads, land"))
        with mock.patch("ground_check.site_flatness", return_value=None), \
                mock.patch("soil.site_soils", return_value=[CREEK_BED]), \
                mock.patch("roads.download_roads", return_value=[]), \
                mock.patch("map_service.features_under", return_value=[]), \
                mock.patch("land.manager_names", return_value={}):
            button.click().run()
        self.assertFalse(self.app.exception)
        table = next(d.value for d in self.app.dataframe if "soil_check" in d.value)
        self.assertEqual(set(table["soil_check"]), {"wet"})
        self.assertEqual(set(table["ground_check"]), {"no data"})
        self.assertEqual(set(table["road_check"]), {"no mapped road"})
        self.assertEqual(set(table["land_check"]), {"private"})
        self.assertEqual(set(table["airspace_check"]), {"clear"})
        self.assertEqual(set(table["flood_check"]), {"not mapped"})

    def test_the_scans_tab_hides_sites_with_a_chosen_problem(self):
        table = next(d.value for d in self.app.dataframe if "build_rank" in d.value)
        self.assertTrue(table["build_rank"].notna().all())              # only checked sites by default
        self.assertTrue(table["problems"].str.contains("road_check:").any())
        hide = next(m for m in self.app.multiselect if m.label == "Hide sites with these problems")
        hide.set_value(["road_check"]).run()
        table = next(d.value for d in self.app.dataframe if "build_rank" in d.value)
        self.assertFalse(table["problems"].str.contains("road_check:").any())
        self.assertGreater(len(table), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
