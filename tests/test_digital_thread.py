"""
Tests for digital_thread.py, using the repo's requirements.json and windrunner_ground_ops.sysml.

Everything here is offline: no GIS data, network, or API key. Verification is tested on hand-made sites,
and LLM-drafted tests come from a fake chat function. Run from the project folder:
    python -m unittest discover tests -v

THE TRICKS USED HERE
  - HAND-MADE SITES (site() below). Instead of running the real GIS screen, the verification tests
    build a few sites with exactly the values they need, e.g. one site 12 km from a turbine, to prove
    REQ-006 FAILS when it should. Real data can't easily give you a failing case on demand.
  - A FAKE LLM (fake_chat below). digital_thread's LLM functions take `chat` as an argument, so a test
    can pass in a plain function that returns a chosen reply. That lets us feed the harness good and
    bad drafted tests and check it sorts them correctly, every time, with no AI involved.
  - THE REAL INPUT FILES. The PlantedMistakes tests read the actual requirements.json and .sysml, so
    if someone edits those files and accidentally removes (or adds) a problem, a test says so.

See tests/test_llm.py for the unittest basics (test_ methods, assertEqual, skips).
"""
import json
import os
import sys
import unittest

# The project folder (one level above tests/), added to the import path so "import digital_thread" works.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import digital_thread as dt  # noqa: E402

# Load the real input files once, shared by every test below.
with open(os.path.join(ROOT, dt.REQ_FILE)) as f:
    REQS = json.load(f)["requirements"]
with open(os.path.join(ROOT, dt.MODEL_FILE)) as f:
    MODEL_TEXT = f.read()
REQ = {r["id"]: r for r in REQS}


def site(grade=0.5, turbine_m=3000, penetrations=0, length=1830, wind_pct=98.0, flood_pct=0.0, obstacles=0):
    """A hand-made site with just the fields verification looks at. Defaults are a 'good' site."""
    return {"strip_length_m": length, "end_to_end_grade_pct": grade, "part77_penetrations": penetrations,
            "nearest_turbine_m": turbine_m, "wind_coverage_pct": wind_pct, "flood_soil_pct": flood_pct,
            "obstacle_penetrations": obstacles}


def fake_chat(tests):
    """A stand-in for llm.chat that always replies with these drafted tests as JSON."""
    return lambda *args, **kwargs: json.dumps({"tests": tests})


class ParseModel(unittest.TestCase):
    """Does the parser read the .sysml file correctly (part 2)?"""

    def setUp(self):
        """Runs before EACH test in this class, so every test starts from a freshly parsed model."""
        self.model = dt.parse_model(MODEL_TEXT)

    def test_reads_the_eleven_modeled_requirements(self):
        self.assertEqual(sorted(self.model),
                         [f"REQ-00{i}" for i in range(1, 8)] + ["REQ-010", "REQ-011", "REQ-012", "REQ-013"])

    def test_reads_constraints(self):
        self.assertEqual(self.model["REQ-001"]["constraint"], {"attr": "strip.lengthM", "op": ">=", "value": 1830.0})
        self.assertEqual(self.model["REQ-004"]["constraint"]["op"], "==")
        self.assertEqual(self.model["REQ-007"]["constraint"]["value"], [20.0, 30.0, 40.0, 60.0])

    def test_reads_satisfy_links(self):
        self.assertEqual(self.model["REQ-001"]["satisfied_by"], ["candidateSite.strip"])
        self.assertEqual(self.model["REQ-004"]["satisfied_by"], ["candidateSite.approach"])


class PlantedMistakes(unittest.TestCase):
    """The demo plants problems on purpose; the checks must find exactly those."""

    def test_quality_check_flags_only_req_008_and_009(self):
        flagged = [r["id"] for r in REQS if dt.check_quality(r)]
        self.assertEqual(flagged, ["REQ-008", "REQ-009"])

    def test_model_vs_text_check_flags_only_req_003(self):
        model = dt.parse_model(MODEL_TEXT)
        flagged = [r["id"] for r in REQS if dt.check_consistency(r, model.get(r["id"]))]
        self.assertEqual(flagged, ["REQ-003"])

    def test_req_008_to_010_are_not_modeled(self):
        model = dt.parse_model(MODEL_TEXT)
        self.assertEqual([r["id"] for r in REQS if r["id"] not in model], ["REQ-008", "REQ-009"])


class ModelDrivesSettings(unittest.TestCase):
    """The thread itself (part 4): do the model's numbers become the screen's settings?"""

    def test_settings_come_from_the_model(self):
        settings, provenance = dt.derive_settings(dt.parse_model(MODEL_TEXT))
        self.assertEqual(settings, {"strip_length_m": 1830.0, "max_slope_pct": 1.5, "allow_rough_pct": 5.0, "allow_wet_pct": 5.0,
                                    "min_turbine_clearance_m": 1000.0, "max_dist_to_turbine_m": 10000.0})
        self.assertEqual(provenance, {"strip_length_m": "REQ-001", "max_slope_pct": "REQ-002",
                                      "allow_rough_pct": "REQ-011", "allow_wet_pct": "REQ-012",
                                      "min_turbine_clearance_m": "REQ-005", "max_dist_to_turbine_m": "REQ-006"})

    def test_changing_the_model_changes_the_setting_and_is_flagged(self):
        # The README's "things to try", done in memory: edit the model's number, and both the setting
        # follows AND the model-vs-text check notices the model no longer matches the requirement.
        model = dt.parse_model(MODEL_TEXT.replace("strip.lengthM >= 1830", "strip.lengthM >= 2400"))
        settings, _ = dt.derive_settings(model)
        self.assertEqual(settings["strip_length_m"], 2400.0)
        self.assertTrue(dt.check_consistency(REQ["REQ-001"], model["REQ-001"]))


class Verification(unittest.TestCase):
    """Part 5 and the traceability status (part 7), on hand-made sites."""

    def setUp(self):
        self.model = dt.parse_model(MODEL_TEXT)
        _, self.provenance = dt.derive_settings(self.model)
        self.text = {r["id"]: r["text"] for r in REQS}

    def test_pass_fail_and_the_texts_threshold(self):
        # Site 2 is built to break two things on purpose: 12 km from a turbine (REQ-006 allows 10 km),
        # and a 1.1% end-to-end grade (fine under the model's 1.2, too steep under the text's 1.0).
        sites = [site(grade=0.5, turbine_m=3000), site(grade=1.1, turbine_m=12000)]
        v = dt.verify(self.model, sites, self.provenance, self.text, inconsistent={"REQ-003"})
        self.assertEqual(v["REQ-001"][0], "PASS")
        self.assertEqual(v["REQ-006"], ("FAIL", "1/2 sites meet site.distanceToNearestTurbineM <= 10000"))
        self.assertEqual(v["REQ-003"][0], "PASS")                      # both meet the model's 1.2...
        self.assertIn("under the text's 1.0 instead, 1/2 would pass", v["REQ-003"][1])   # ...one fails 1.0
        self.assertEqual(v["REQ-002"][0], "PASS (by design)")
        self.assertEqual(v["REQ-007"][0], "PASS (by design)")

    def test_no_sites_means_no_data(self):
        v = dt.verify(self.model, [], self.provenance, self.text)
        self.assertEqual(v["REQ-001"][0], "NO DATA")

    def test_traceability_status(self):
        sites = [site(turbine_m=12000)]           # one site, too far from the turbines
        model = self.model
        quality = {r["id"]: dt.check_quality(r) for r in REQS}
        consistency = {r["id"]: dt.check_consistency(r, model.get(r["id"])) for r in REQS}
        v = dt.verify(model, sites, self.provenance, self.text, inconsistent={"REQ-003"})
        rows = dt.build_trace(REQS, model, quality, consistency, self.provenance, v, dt.template_tests(model))
        status = {row["requirement"]: row["status"] for row in rows}
        self.assertEqual(status["REQ-001"], "OK")
        self.assertEqual(status["REQ-003"], "INCONSISTENT")
        self.assertEqual(status["REQ-006"], "FAILING")
        self.assertEqual(status["REQ-008"], "NEEDS REWRITE; GAP: not in model")
        self.assertEqual(status["REQ-010"], "OK")              # modeled and verified since wind.py

    def test_a_site_badly_aligned_with_the_wind_fails_req_010(self):
        v = dt.verify(self.model, [site(), site(wind_pct=93.0)], self.provenance)
        self.assertEqual(v["REQ-010"], ("FAIL", "1/2 sites meet strip.windCoveragePct >= 95"))

    def test_flood_prone_soil_is_measured_not_assumed(self):
        v = dt.verify(self.model, [site(), site(flood_pct=40.0)], self.provenance)
        self.assertEqual(v["REQ-012"], ("FAIL", "1/2 sites meet strip.floodSoilPct <= 5"))
        no_soil_map = site()
        del no_soil_map["flood_soil_pct"]
        v = dt.verify(self.model, [no_soil_map], self.provenance)
        self.assertEqual(v["REQ-012"][0], "NO DATA")

    def test_power_lines_and_towers_are_checked_apart_from_turbines(self):
        v = dt.verify(self.model, [site(), site(obstacles=2)], self.provenance)
        self.assertEqual(v["REQ-013"], ("FAIL", "1/2 sites meet approach.obstaclePenetrations == 0"))
        self.assertEqual(v["REQ-004"][0], "PASS")


class CheckAnyRun(unittest.TestCase):
    """check_run(): checking a run whose settings did NOT come from the model, such as the agent's pick."""

    def setUp(self):
        self.model = dt.parse_model(MODEL_TEXT)

    def test_too_much_rough_ground_fails_req_011(self):
        loose = {**dt.w.DEFAULT_SETTINGS, "allow_rough_pct": 10}
        self.assertEqual(dt.check_run(self.model, loose, [site()])["REQ-011"][0], "FAIL")
        normal = dict(dt.w.DEFAULT_SETTINGS)                    # the screen's default, 5%
        self.assertEqual(dt.check_run(self.model, normal, [site()])["REQ-011"][0], "PASS (by design)")

    def test_the_agents_old_pick_fails_req_005(self):
        # The pick that exposed the problem: a 500 m clearance setting, so a site only 516 m from a turbine.
        settings = {"max_slope_pct": 1.5, "min_separation_m": 3000, "max_dist_to_turbine_m": 3000,
                    "min_turbine_clearance_m": 500}
        r = dt.check_run(self.model, settings, [site(turbine_m=2970), site(turbine_m=516)])
        self.assertEqual(r["REQ-005"], ("FAIL", "1/2 sites meet site.distanceToNearestTurbineM >= 1000"))
        self.assertEqual(r["REQ-002"][0], "PASS (by design)")    # its slope limit was within REQ-002

    def test_a_slope_setting_looser_than_req_002_fails(self):
        # No result column holds the per-pixel slope, so REQ-002 is checked against the run's setting.
        r = dt.check_run(self.model, {"max_slope_pct": 2.0}, [site()])
        self.assertEqual(r["REQ-002"],
                         ("FAIL", "the run's max_slope_pct was 2, looser than strip.maxPointGradePct <= 1.5"))

    def test_a_run_inside_the_requirements_has_no_failures(self):
        r = dt.check_run(self.model, dict(dt.w.DEFAULT_SETTINGS), [site(), site(turbine_m=8000)])
        self.assertNotIn("FAIL", [status for status, _ in r.values()])


class TestCases(unittest.TestCase):
    """Part 6: the automatic tests, and the harness that checks LLM-drafted tests."""

    def setUp(self):
        self.model = dt.parse_model(MODEL_TEXT)

    def test_one_template_test_per_modeled_requirement(self):
        tests = dt.template_tests(self.model)
        self.assertEqual([t["requirement_id"] for t in tests], sorted(self.model))

    def test_harness_accepts_good_drafts_and_rejects_bad_ones(self):
        # Six drafts the "LLM" returns: two good ones, and one of each kind of mistake.
        drafts = [
            # an "==" threshold counts; this correct REQ-004 test used to be rejected (a regression test)
            {"test_id": "OK-1", "requirement_id": "REQ-004", "procedure": "check the approach surfaces",
             "pass_criteria": "approach.turbinePenetrations == 0"},
            {"test_id": "OK-2", "requirement_id": "REQ-001", "procedure": "measure the strip",
             "pass_criteria": "usable length >= 1,830 m"},
            {"test_id": "BAD-1", "requirement_id": "REQ-001", "procedure": "measure the strip",
             "pass_criteria": "the strip is long enough"},                          # no threshold
            {"test_id": "BAD-2", "requirement_id": "REQ-999", "procedure": "x", "pass_criteria": "y >= 5"},   # fake ID
            {"test_id": "BAD-3", "requirement_id": "REQ-010", "procedure": "x",
             "pass_criteria": "N/A - pending clarification"},                       # left out the 95%
            {"test_id": "BAD-4", "requirement_id": "REQ-002", "pass_criteria": "slope <= 1.5"},   # no procedure
        ]
        accepted, rejected = dt.llm_tests(REQS, self.model, fake_chat(drafts))
        self.assertEqual([t["test_id"] for t in accepted], ["OK-1", "OK-2"])
        reasons = {t["test_id"]: t["reason"] for t in rejected}
        self.assertEqual(reasons["BAD-1"], "pass criteria leave out the requirement's threshold")
        self.assertEqual(reasons["BAD-2"], "cites unknown requirement REQ-999")
        self.assertEqual(reasons["BAD-3"], "pass criteria leave out the requirement's threshold")
        self.assertIn("missing", reasons["BAD-4"])

    def test_reply_that_is_not_json_is_ignored(self):
        accepted, rejected = dt.llm_tests(REQS, self.model, lambda *a, **k: "Sorry, I can't help with that.")
        self.assertEqual((accepted, rejected), ([], []))



class LlmUnreachable(unittest.TestCase):
    """A dropped connection mid-run must not lose the thread's results (it once crashed the whole step)."""

    def test_the_thread_carries_on_with_the_rules_only(self):
        import types
        from unittest import mock

        from openai import APIConnectionError

        class NetworkDown(APIConnectionError):
            def __init__(self):                       # skip the real constructor, which wants an HTTP request
                Exception.__init__(self, "network down")

        def no_network(*args, **kwargs):
            raise NetworkDown()
        fake_llm = types.SimpleNamespace(chat=no_network)
        no_key_needed = {"NVIDIA_API_KEY": "test-key"}
        with mock.patch.dict(sys.modules, {"llm": fake_llm}), mock.patch.dict(os.environ, no_key_needed):
            result = dt.llm_steps(REQS, dt.parse_model(MODEL_TEXT), {r["id"]: [] for r in REQS}, use_llm=True)
        self.assertEqual(result, ([], [], []))

if __name__ == "__main__":
    unittest.main(verbosity=2)
