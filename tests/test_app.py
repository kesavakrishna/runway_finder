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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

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
        self.assertEqual(len(self.panel()), 8)                       # the 8 modeled requirements
        self.assertTrue(all("FAIL" not in line for line in self.panel()))   # the defaults break nothing

    def test_dragging_clearance_below_1000_m_fails_req_005(self):
        self.app.slider(key="min_turbine_clearance_m").set_value(500).run()
        failing = [line for line in self.panel() if "FAIL" in line]
        self.assertEqual(len(failing), 1)
        self.assertIn("REQ-005", failing[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
