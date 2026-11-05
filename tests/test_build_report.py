"""
Tests for build_report.py: nesting other reports' headings, and coping with missing steps.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import build_report as br  # noqa: E402


class InAnEmptyFolder(unittest.TestCase):
    """Point the builder at a temporary folder, so each test controls exactly which files exist."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.patch = mock.patch.object(br, "HERE", self.dir)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.dir)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_embed_drops_the_title_and_nests_headings(self):
        self.write("r.md", "# Its title\n\n## Summary\ntext\n```\n# not a heading\n```\n### Detail")
        self.assertEqual(br.embed("r.md"), "#### Summary\ntext\n```\n# not a heading\n```\n##### Detail")

    def test_report_builds_with_no_outputs_at_all(self):
        text = br.build()                               # nothing has been run in this folder
        self.assertIn("## At a glance", text)
        self.assertEqual(text.count("not run yet"), 5)  # one per step
        self.assertIn("Run `python site_report.py` to produce it", text)

    def test_an_unreadable_file_doesnt_sink_the_report(self):
        self.write("run_settings.json", "{ this is not json")
        self.assertIn("couldn't summarize", br.glance(br.gis_headline, ["run_settings.json"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
