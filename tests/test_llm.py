r"""
Tests for llm.py: .env loading, default model and token limit, and the empty-reply guard.

Uses a fake OpenAI client, so no network or API key is needed. Environment tests run in a subprocess so
each gets a clean environment. Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

HAS_ENV_FILE = os.path.exists(os.path.join(ROOT, ".env"))
HAS_RESULTS = os.path.exists(os.path.join(ROOT, "windrunner_candidates.csv"))
HAS_DATA = (os.path.exists(os.path.join(ROOT, "layers_cache.npz"))
            and any(f.startswith("uswtdb") and f.endswith(".csv") for f in os.listdir(ROOT)))
MSG = [{"role": "user", "content": "hi"}]


def setUpModule():
    os.chdir(ROOT)                                    # the scripts read their inputs from the working folder
    import llm  # noqa: F401  (loads .env first, so a real key wins if present)
    os.environ.setdefault("NVIDIA_API_KEY", "test-key")   # in-process only; the fake client never sends it


def run_py(code, cwd, extra_env=None):
    """Run Python code in a fresh process without NVIDIA_API_KEY or NIM_MODEL from this environment."""
    env = {k: v for k, v in os.environ.items() if k not in ("NVIDIA_API_KEY", "NIM_MODEL")}
    env.update(extra_env or {})
    p = subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr).strip()


def fake_openai(content, finish_reason):
    """Patch openai.OpenAI with a client whose every reply has this content and finish_reason."""
    resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content),
                                                    finish_reason=finish_reason)])
    client = mock.MagicMock()
    client.chat.completions.create.return_value = resp
    return mock.patch("openai.OpenAI", return_value=client), client


class EnvLoading(unittest.TestCase):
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
            self.assertNotIn("Traceback", out)
        finally:
            shutil.rmtree(d)


class Defaults(unittest.TestCase):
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
        kw = client.chat.completions.create.call_args.kwargs
        self.assertEqual((kw["model"], kw["max_tokens"]), (llm.DEFAULT_MODEL, 16000))


class EmptyReplyGuard(unittest.TestCase):
    def test_normal_reply_is_returned(self):
        import llm
        patcher, _ = fake_openai("a real answer", "stop")
        with patcher:
            self.assertEqual(llm.chat(MSG), "a real answer")

    def test_out_of_tokens_gives_clear_message(self):
        import llm
        for content in (None, ""):
            with self.subTest(content=content):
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

    @unittest.skipUnless(HAS_RESULTS, "run windrunner_strip_finder.py first")
    def test_site_report_stops_cleanly_and_keeps_old_report(self):
        import site_report
        report = os.path.join(ROOT, "site_report.md")
        before = os.path.getmtime(report) if os.path.exists(report) else None
        patcher, _ = fake_openai(None, "length")
        with patcher, self.assertRaises(SystemExit) as cm:      # used to crash with TypeError on None
            site_report.main()
        self.assertIn("used all max_tokens", str(cm.exception.code))
        self.assertEqual(os.path.getmtime(report) if os.path.exists(report) else None, before)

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
