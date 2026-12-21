"""
Tests for photo_check.py with a fake model and a made-up photo (no internet, no LLM).
Run from the project folder:
    python -m unittest discover tests -v
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import photo_check as pc  # noqa: E402
import place  # noqa: E402

NOTHING = dict.fromkeys(pc.THINGS, False)


def reply(**seen):
    return json.dumps({name: "yes" if seen.get(name) else "no" for name in pc.THINGS})


class Replies(unittest.TestCase):
    def ask(self, *replies):
        chat = mock.Mock(side_effect=replies)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "photo.jpg")
            with open(path, "wb") as f:
                f.write(b"a photo")
            return pc.look(path, chat=chat), pc.look(path, chat=chat), chat.call_count

    def test_a_good_reply_is_read_and_cached(self):
        first, second, calls = self.ask("Sure!\n" + reply(road=True))
        self.assertEqual(first, {**NOTHING, "road": True})
        self.assertEqual((second, calls), (first, 1))

    def test_a_reply_that_leaves_something_out_is_asked_again(self):
        first, _, calls = self.ask('{"road": "maybe"}', reply(channel=True))
        self.assertEqual((first["channel"], calls), (True, 2))

    def test_a_model_that_never_answers_properly_gives_no_data_not_a_clear_site(self):
        first, _, _ = self.ask(*["I see a field."] * 4)
        self.assertIsNone(first)
        self.assertEqual(pc.summarize([NOTHING, None, NOTHING])["photo_check"], "no data")


class Verdict(unittest.TestCase):
    def test_the_code_decides_what_needs_a_closer_look(self):
        self.assertEqual(pc.summarize([NOTHING, {**NOTHING, "road": True}]),
                         {"photo_finds": "road", "photo_check": "look closer"})
        self.assertEqual(pc.summarize([{**NOTHING, "field_boundary": True}])["photo_check"], "nothing seen")
        self.assertEqual(pc.summarize([NOTHING])["photo_finds"], "nothing")

    def test_the_score_counts_finds_and_false_alarms_and_skips_unsure_labels(self):
        none = dict.fromkeys(pc.THINGS, "no")
        labels = {"a": {**none, "road": "yes"}, "b": {**none, "road": "yes"}, "c": none, "d": {**none, "road": "unsure"}}
        saw_road = {**NOTHING, "road": True}
        result = pc.score(labels, {"a": saw_road, "b": NOTHING, "c": saw_road, "d": saw_road})
        self.assertEqual(result["road"], {"there": 2, "found": 1, "not_there": 1, "false_alarms": 1})


class Straighten(unittest.TestCase):
    def test_a_road_across_the_middle_of_a_slanted_strip_lands_in_the_middle(self):
        size, half = 2200, 1100.0                       # a 1 m per pixel photo centered on the strip
        x, y, angle, length = 600000.0, 4350000.0, 30, 1830
        _, _, u = pc.w.runway_ends(x, y, angle, length)
        east, north = np.meshgrid(np.arange(size) - half, half - np.arange(size))
        photo = np.zeros((size, size, 3), dtype="uint8")
        photo[np.abs(east * u[0] + north * u[1]) < 10] = (255, 0, 0)        # 20 m wide, square to the runway
        extent = [x - half, x + half - 1, y - half + 1, y + half]
        with mock.patch.object(pc.aerial, "download", return_value=(photo, extent, place.UTM_CRS, 2025)):
            strip = pc.straighten(x, y, angle, length)
        road = np.where((strip[strip.shape[0] // 2] == (255, 0, 0)).all(axis=1))[0]
        self.assertAlmostEqual(road.mean(), strip.shape[1] / 2, delta=4)
        self.assertAlmostEqual(len(road) * pc.PIXEL_M, 20, delta=2)


class Lines(unittest.TestCase):
    @staticmethod
    def score(draw):
        """line_score of a plain field photo, shaped like a straightened section, after draw(pixels)."""
        from PIL import Image
        rows, cols = np.mgrid[0:367, 0:600]
        pixels = np.random.default_rng(0).normal(120, 6, rows.shape)        # a field, with some texture
        draw(pixels, rows, cols)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "section.jpg")
            Image.fromarray(np.clip(pixels, 0, 255).astype("uint8")).convert("RGB").save(path)
            return pc.line_score(path)

    def test_a_slanted_track_across_the_strip_is_found(self):
        def track(p, rows, cols):
            p[np.abs((cols - 300) - (rows - 183) * np.tan(np.radians(30))) < 4] += 40   # 5 m wide, lighter
        self.assertGreater(self.score(track), pc.LINE_FOUND)

    def test_a_plain_field_and_an_edge_along_the_strip_are_not(self):
        self.assertLess(self.score(lambda p, rows, cols: None), pc.LINE_FOUND)
        self.assertLess(self.score(lambda p, rows, cols: p.__setitem__(rows == 183, 250)), pc.LINE_FOUND)


if __name__ == "__main__":
    unittest.main(verbosity=2)
