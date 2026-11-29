r"""
Tests for llm.py: .env loading, default model and token limit, and the empty-reply guard.

Uses a fake OpenAI client, so no network or API key is needed. Environment tests run in a subprocess so
each gets a clean environment. Run from the project folder:
    python -m unittest discover tests -v

HOW THESE TESTS WORK (unittest basics)
  - Every method whose name starts with test_ is one test. "discover" finds every tests/test*.py file
    and runs them all.
  - Tests are grouped into classes by topic (EnvLoading, Defaults, EmptyReplyGuard).
  - Each test sets something up, runs the code, and asserts what must be true:
      assertEqual(a, b)   fails unless a == b
      assertIn(a, b)      fails unless a is inside b (e.g. a phrase inside an error message)
      assertRaises(X)     fails unless the code inside the "with" block raises error X
  - @unittest.skipUnless(condition, reason) skips a test when something it needs is missing (like a
    .env file), so a fresh copy of the repo shows "skipped" instead of a misleading failure.

TWO TRICKS FOR TESTING CODE THAT TALKS TO AN AI SERVICE
  1. A FAKE client (fake_openai below). mock.patch temporarily swaps the real OpenAI class for a
     stand-in that returns whatever reply we choose: a normal answer, an empty one, one that ran out
     of tokens. llm.chat() runs its real code, but nothing goes over the network, and the stand-in
     records what it was sent, so a test can check the model name and token limit.
  2. A SUBPROCESS (run_py below). llm.py reads .env the moment it's imported, and Python imports a
     file only once per program. To test "what happens on a fresh start with no key", or with a
     different NIM_MODEL, each of those tests starts a brand-new Python process with exactly the
     environment we choose.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

# The project folder (one level above tests/), added to the import path so "import llm" works.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# What's available on this computer. Tests that need something missing are skipped, not failed.
HAS_ENV_FILE = os.path.exists(os.path.join(ROOT, ".env"))
HAS_RESULTS = os.path.exists(os.path.join(ROOT, "windrunner_candidates.csv"))
HAS_DATA = (os.path.exists(os.path.join(ROOT, "layers_cache.npz"))
            and any(f.startswith("uswtdb") and f.endswith(".csv") for f in os.listdir(ROOT)))
MSG = [{"role": "user", "content": "hi"}]


def setUpModule():
    """Runs once, before any test in this file."""
    os.chdir(ROOT)                                    # the scripts read their inputs from the working folder
    import llm  # noqa: F401  (loads .env first, so a real key wins if present)
    os.environ.setdefault("NVIDIA_API_KEY", "test-key")   # in-process only; the fake client never sends it


def run_py(code, cwd, extra_env=None):
    """Run Python code in a fresh process without NVIDIA_API_KEY or NIM_MODEL from this environment."""
    env = {k: v for k, v in os.environ.items() if k not in ("NVIDIA_API_KEY", "NIM_MODEL")}
    env.update(extra_env or {})
    p = subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr).strip()     # (exit code, everything it printed)


def fake_openai(content, finish_reason):
    """
    Patch openai.OpenAI with a client whose every reply has this content and finish_reason.
    The reply is built to look like the real API's: resp.choices[0].message.content and
    resp.choices[0].finish_reason. SimpleNamespace is just a quick object with those attributes.
    MagicMock is a stand-in object that accepts any call and remembers it (see call_args below).
    Use it as:  with patcher: ...  The real OpenAI class is put back when the "with" block ends.
    """
    resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content),
                                                    finish_reason=finish_reason)])
    client = mock.MagicMock()
    client.chat.completions.create.return_value = resp
    return mock.patch("openai.OpenAI", return_value=client), client


class EnvLoading(unittest.TestCase):
    """Is the API key found in the right places, and is a missing key reported clearly?"""

    @unittest.skipUnless(HAS_ENV_FILE, "no .env file")
    def test_key_read_from_env_file_when_run_from_another_folder(self):
        code = (f"import sys; sys.path.insert(0, {ROOT!r}); import os, llm; "
                "print('LOADED' if os.environ.get('NVIDIA_API_KEY') else 'MISSING')")
        self.assertEqual(run_py(code, cwd=tempfile.gettempdir()), (0, "LOADED"))

    def test_terminal_variable_wins_over_env_file(self):
        code = f"import sys; sys.path.insert(0, {ROOT!r}); import os, llm; print(os.environ['NVIDIA_API_KEY'])"
        self.assertEqual(run_py(code, cwd=ROOT, extra_env={"NVIDIA_API_KEY": "from-terminal"}), (0, "from-terminal"))

    def test_no_key_anywhere_gives_clear_message(self):
        d = tempfile.mkdtemp()                        # a copy of llm.py with no .env beside it
        try:
            shutil.copy(os.path.join(ROOT, "llm.py"), d)
            code = f"import sys; sys.path.insert(0, {d!r}); import llm; llm.chat([{{'role':'user','content':'hi'}}])"
            rc, out = run_py(code, cwd=d)
            self.assertEqual(rc, 1)
            self.assertIn("Set NVIDIA_API_KEY in a .env file", out)
            self.assertNotIn("Traceback", out)        # a clear message, not a long error dump
        finally:
            shutil.rmtree(d)                          # "finally" cleans up even if the test fails


class Defaults(unittest.TestCase):
    """The model and token limit that fixed the original failures."""

    def test_default_model_and_token_limit(self):
        code = (f"import sys, inspect; sys.path.insert(0, {ROOT!r}); import llm; "
                "print(llm.DEFAULT_MODEL, inspect.signature(llm.chat).parameters['max_tokens'].default)")
        self.assertEqual(run_py(code, cwd=ROOT), (0, "nvidia/nemotron-3.5-lightning-30b-a3b 16000"))

    def test_nim_model_override(self):
        code = f"import sys; sys.path.insert(0, {ROOT!r}); import llm; print(llm.DEFAULT_MODEL)"
        self.assertEqual(run_py(code, cwd=ROOT, extra_env={"NIM_MODEL": "some/other-model"}), (0, "some/other-model"))

    def test_model_and_token_limit_are_sent_to_the_api(self):
        import llm
        patcher, client = fake_openai("hello", "stop")
        with patcher:
            llm.chat(MSG)
        # The fake remembers how it was called, so we can check what would have been sent to NVIDIA.
        kw = client.chat.completions.create.call_args.kwargs
        self.assertEqual((kw["model"], kw["max_tokens"]), (llm.DEFAULT_MODEL, 16000))


class EmptyReplyGuard(unittest.TestCase):
    """An empty reply must stop with a clear message, not the old TypeError crash."""

    def test_normal_reply_is_returned(self):
        import llm
        patcher, _ = fake_openai("a real answer", "stop")
        with patcher:
            self.assertEqual(llm.chat(MSG), "a real answer")

    def test_out_of_tokens_gives_clear_message(self):
        import llm
        for content in (None, ""):
            with self.subTest(content=content):       # subTest reports each loop case separately
                patcher, _ = fake_openai(content, "length")
                with patcher, self.assertRaises(SystemExit) as cm:
                    llm.chat(MSG)
                self.assertIn("used all max_tokens=16000 thinking", str(cm.exception.code))

    def test_empty_reply_for_another_reason(self):
        import llm
        patcher, _ = fake_openai(None, "content_filter")
        with patcher, self.assertRaises(SystemExit) as cm:
            llm.chat(MSG)
        self.assertIn("returned an empty reply (finish_reason='content_filter')", str(cm.exception.code))

    def test_running_out_of_thinking_falls_back_to_thinking_off(self):
        import llm
        patcher, client = fake_openai(None, "length")
        answer = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="an answer"),
                                                          finish_reason="stop")])
        ran_out = client.chat.completions.create.return_value
        client.chat.completions.create.side_effect = [ran_out, ran_out, answer]   # out, out, then fine
        with patcher, mock.patch("builtins.print"):
            self.assertEqual(llm.chat(MSG), "an answer")
        self.assertTrue(llm.wrote_without_thinking())
        last = client.chat.completions.create.call_args.kwargs
        self.assertEqual(last["extra_body"], {"chat_template_kwargs": {"enable_thinking": False}})

    def test_an_answer_cut_off_by_the_token_limit_is_retried_not_returned(self):
        # From a real run: the model thought for 14,300 tokens, then hit the limit 1,700 tokens into
        # its answer. That half-written answer used to be returned as if it were complete.
        import llm
        def reply(text, finish):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text),
                                                            finish_reason=finish)])
        cut_off, whole = reply("Rank 1: flat. Rank 2:", "length"), reply("the whole answer", "stop")
        patcher, client = fake_openai(None, "stop")
        client.chat.completions.create.side_effect = [cut_off, whole]
        with patcher, mock.patch("builtins.print"):
            self.assertEqual(llm.chat(MSG), "the whole answer")

    def test_a_first_try_answer_is_not_marked(self):
        import llm
        patcher, client = fake_openai("fine", "stop")
        with patcher:
            llm.chat(MSG)
        self.assertFalse(llm.wrote_without_thinking())
        self.assertNotIn("extra_body", client.chat.completions.create.call_args.kwargs)

    # The next two are REGRESSION tests: they recreate the exact situation that used to crash
    # (a reply with no text) in the two real scripts, so the bug can't quietly come back.

    @unittest.skipUnless(HAS_RESULTS, "run windrunner_strip_finder.py first")
    def test_site_report_stops_cleanly_and_keeps_old_report(self):
        import site_report
        report = os.path.join(ROOT, "site_report.md")
        before = os.path.getmtime(report) if os.path.exists(report) else None   # file's last-modified time
        patcher, _ = fake_openai(None, "length")
        with patcher, self.assertRaises(SystemExit) as cm:      # used to crash with TypeError on None
            site_report.main()
        self.assertIn("used all max_tokens", str(cm.exception.code))
        self.assertEqual(os.path.getmtime(report) if os.path.exists(report) else None, before)   # not overwritten

    @unittest.skipUnless(HAS_DATA, "needs layers_cache.npz and the USGS turbine CSV")
    def test_agent_tuner_stops_cleanly(self):
        import agent_tuner
        import windrunner_strip_finder as w
        prep = w.prepare()
        patcher, _ = fake_openai(None, "length")
        with patcher, self.assertRaises(SystemExit) as cm:      # used to crash with TypeError in parse_json
            agent_tuner.tune(prep, rounds=1)
        self.assertIn("used all max_tokens", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main(verbosity=2)
