"""
Tests for project_data.py, the data layer: every source is known, fresh-ness is reported, and a missing
file says how to make it.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import project_data as pdata  # noqa: E402


class DataLayer(unittest.TestCase):
    def test_input_files_load_in_their_natural_shape(self):
        self.assertIn("requirements", pdata.load("requirements"))        # .json -> dict
        self.assertIn("requirement def", pdata.load("model"))            # .sysml -> text

    def test_every_source_reports_where_it_came_from(self):
        for entry in pdata.catalog():
            self.assertEqual(set(entry), {"name", "file", "about", "made_by", "updated"})
        self.assertIsNotNone(pdata.source("requirements")["updated"])

    def test_a_missing_file_says_how_to_make_it(self):
        with mock.patch.object(pdata, "HERE", tempfile.mkdtemp()):
            self.assertIsNone(pdata.source("sites")["updated"])
            with self.assertRaises(FileNotFoundError) as e:
                pdata.load("sites")
        self.assertIn("python windrunner_strip_finder.py", str(e.exception))

    def test_an_unknown_source_is_refused(self):
        with self.assertRaises(KeyError):
            pdata.load("passwords")


if __name__ == "__main__":
    unittest.main(verbosity=2)
