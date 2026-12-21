"""
Tests for map_service.py: asking a map service about a strip, without the internet.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import map_service  # noqa: E402
import place  # noqa: E402


class NoProjection:
    """Stands in for pyproj: the map's metres are used as degrees."""
    @staticmethod
    def transform(x, y):
        return x, y


def reply(body):
    r = mock.Mock(ok=True)
    r.json.return_value = body
    return r


class FeaturesUnder(unittest.TestCase):
    def ask(self, body, distance_m=0):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(place, "path", lambda p: os.path.join(folder, p)), \
                mock.patch("requests.post", return_value=reply(body)) as post:
            found = map_service.features_under("https://x", "A", "test", 0, 0, 0, 1830, NoProjection,
                                               distance_m=distance_m)
            cached = os.listdir(os.path.join(folder, map_service.CACHE_DIR))
            again = map_service.features_under("https://x", "A", "test", 0, 0, 0, 1830, NoProjection,
                                               distance_m=distance_m)
        return found, cached, again, post

    def test_the_answer_is_cached_and_not_asked_twice(self):
        found, cached, again, post = self.ask({"features": [{"attributes": {"A": 1}}]})
        self.assertEqual(found, [{"A": 1}])
        self.assertEqual(again, found)
        self.assertEqual(len(cached), 1)
        post.assert_called_once()

    def test_an_error_inside_an_ok_reply_is_an_error_and_not_cached(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(place, "path", lambda p: os.path.join(folder, p)), \
                mock.patch("requests.post", return_value=reply({"error": {"code": 400, "message": ""}})):
            with self.assertRaises(OSError):
                map_service.features_under("https://x", "A", "test", 0, 0, 0, 1830, NoProjection)
            self.assertFalse(os.path.exists(os.path.join(folder, map_service.CACHE_DIR)))

    def test_a_distance_is_sent_only_when_asked_for(self):           # some servers refuse even a distance of 0
        *_, post = self.ask({"features": []})
        self.assertNotIn("distance", post.call_args.kwargs["data"])
        *_, post = self.ask({"features": []}, distance_m=8000)
        self.assertEqual(post.call_args.kwargs["data"]["distance"], 8000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
