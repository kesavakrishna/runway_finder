"""
Tests for group_claims.py: counts, "all sites" claims and one site's verdict, checked against a small site table. The sentences
marked "real" were written by the LLM. Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import site_report as sr  # noqa: E402

ROUGH, UNSURVEYED = (4, 8, 14), (6, 11)              # Limon's sites; nothing there is wet
SITES = pd.DataFrame({"rank": range(1, 16)})
SITES["ground_check"] = ["rough" if r in ROUGH else "flat" for r in SITES["rank"]]
SITES["soil_check"] = ["unsurveyed" if r in UNSURVEYED else "dry" for r in SITES["rank"]]


class GroupClaims(unittest.TestCase):
    def flags(self, text, sites=SITES):
        return [why for _, why in sr.wrong_comparisons(text, sites)]

    def assert_all_pass(self, *sentences):
        for text in sentences:
            with self.subTest(text):
                self.assertEqual(self.flags(text), [])

    def test_the_two_real_mistakes_are_caught(self):
        self.assertEqual(self.flags("Six sites (ranks 4, 8, 14) are flagged as rough by the ground check, ranks 6 "
                                    "and 11 have unsurveyed soil exceeding 5%, and no sites exhibit wet soil."),
                         ["it says Six but lists 3"])
        self.assertEqual(self.flags("All sites passed the dry soil check and had no Part 77 penetrations."),
                         ["soil_check is not dry for ranks 6, 11"])

    def test_other_wrong_counts_and_every_site_claims_are_caught(self):
        for text in ("Four sites are flagged rough (ranks 4, 8, 14).", "4 of the 15 sites are rough.",
                     "Two sites were flagged as “rough” by the ground check, so inspect them.",
                     "Every site is on dry soil.", "All 15 candidate sites are rated flat.",
                     "No sites are flagged as rough.", "None of the sites has unsurveyed soil.",
                     "Two sites—ranks 4, 8, and 14—need a visit."):
            with self.subTest(text):
                self.assertEqual(len(self.flags(text)), 1)

    def test_true_claims_pass(self):
        self.assert_all_pass(
            "Three sites (ranks 4, 8, and 14) are flagged as rough by the ground check.",
            "3 of the 15 sites are rough.", "Two sites are unsurveyed.", "No sites are classified as wet.",
            "The five sites (ranks 1–5) differ most in earthwork.", "Among ranks 1-3, all sites are flat.")

    def test_wording_it_cannot_judge_is_skipped(self):
        self.assert_all_pass(
            "All other sites were checked as flat.", "Nearly all sites are dry.", "Not all sites are dry.",
            "All sites except ranks 6 and 11 are dry.", "All sites are dry except ranks 6 and 11.",
            "All sites are dry or unsurveyed.", "All sites are flat enough for the 1.5% limit.",
            "At least two sites are rough.", "Ten sites are flat and dry.", "All four sites are flat.",
            "It is the flattest of the 15 sites (rank 1).", "The two smoothest of the 15 sites (ranks 9, 1).",
            "Nine sites fall below 5,000 m (ranks 1 at 2,970 m, 4 at 4,924 m).",
            "If all sites were dry, soil would not matter.", "Two rough sites within 2 km of a turbine are dry.")

    def test_a_group_named_later_does_not_change_the_claim(self):
        self.assert_all_pass(
            "Three sites (ranks 4, 8, 14) are flagged as rough, while ranks 1-3 are flat.",
            # real: "rank 14 to 9,961 m" used to be read as the group "ranks 14 to 9", which is empty
            "Three sites (ranks 4, 8, 14) are flagged rough by ground check, and turbine proximity varies "
            "from 1,006 m at rank 14 to 9,961 m at rank 7.")

    def test_a_wrong_verdict_for_one_site_is_caught(self):
        real = ("Rank 7 has a steep mean slope (0.533%) and a rough ground flag, though its soil is dry and ground is "
                "flat in the p95 measure, but the rough ground flag and higher slope hold it back.")
        self.assertEqual(self.flags(real), ["ground_check is flat for rank 7"])
        for text in ("Rank 11 is close to a turbine, but the wet soil is a serious concern.",
                     "Rank 4 has a flat ground check.", "The ground check flags rank 1 as “rough”.",
                     "Site 6's soil check is dry.", "Rank 8: ground_check flat, 0.574%."):
            with self.subTest(text):
                self.assertEqual(len(self.flags(text)), 1)

    def test_one_sites_verdict_passes_when_true_or_unclear(self):
        self.assert_all_pass(
            "Rank 4 is flagged rough and its soil is dry.", "Rank 1 is not flagged as rough.",
            "Rank 1 has no wet soil.", "With 2% of it on wet soil, rank 1 is still usable.",
            "Rank 7 is less hilly than rank 8, which has a rough ground check.",          # two sites
            "Rank 1 is smoother than the other sites flagged rough.",
            "Rank 12 has the roughest 5% of ground at 1.5%.", "Rank 4 looks nearly flat on the map.")

    def test_a_check_that_has_not_run_is_not_judged(self):
        self.assertEqual(self.flags("All sites are dry.", SITES.drop(columns="soil_check")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
