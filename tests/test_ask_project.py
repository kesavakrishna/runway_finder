"""
Tests for ask_project.py's harness, with a scripted fake LLM and a fake tool, so no key, network or
project outputs are needed.
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import ask_project as ap  # noqa: E402


def fake_runways():
    return {"runways_accepted": 22, "runways_tested": 35}


FAKE_TOOLS = {"runways": (fake_runways, "how many real runways the screen accepts", "none", [])}


def scripted(*replies):
    """A fake chat() that gives these replies in order, and records what it was sent."""
    seen = []

    def chat(messages, temperature=None):
        seen.append([m["content"] for m in messages])
        return replies[min(len(seen), len(replies)) - 1]
    chat.seen = seen
    return chat


class Harness(unittest.TestCase):
    def test_a_tool_result_feeds_the_answer_and_its_numbers_pass(self):
        chat = scripted('{"tool": "runways", "args": {}}',
                        '{"answer": "The screen accepts 22 of 35 real runways."}')
        result = ap.ask("How many real runways pass?", chat=chat, tools=FAKE_TOOLS)
        self.assertEqual(result["answer"], "The screen accepts 22 of 35 real runways.")
        self.assertEqual(result["unverified_numbers"], [])
        self.assertIn('"runways_accepted": 22', chat.seen[1][-1])     # the model saw the real result

    def test_a_number_no_tool_returned_is_flagged(self):
        chat = scripted('{"tool": "runways", "args": {}}',
                        '{"answer": "The screen accepts 27 of 35 real runways."}')
        result = ap.ask("How many real runways pass?", chat=chat, tools=FAKE_TOOLS)
        self.assertEqual([n for n, _ in result["unverified_numbers"]], ["27"])

    def test_the_rule_name_part_77_is_not_an_unverified_number(self):
        chat = scripted('{"tool": "runways", "args": {}}', '{"answer": "None has a Part 77 penetration."}')
        self.assertEqual(ap.ask("?", chat=chat, tools=FAKE_TOOLS)["unverified_numbers"], [])

    def test_an_unknown_tool_gets_an_error_not_a_run(self):
        chat = scripted('{"tool": "delete_everything", "args": {}}', '{"answer": "I could not do that."}')
        result = ap.ask("Clean up", chat=chat, tools=FAKE_TOOLS)
        self.assertIn("unknown tool", str(result["calls"][0]["result"]))

    def test_bad_arguments_get_an_error(self):
        chat = scripted('{"tool": "runways", "args": {"colour": "red"}}', '{"answer": "No."}')
        result = ap.ask("?", chat=chat, tools=FAKE_TOOLS)
        self.assertIn("bad arguments", result["calls"][0]["result"]["error"])

    def test_it_always_ends(self):
        chat = scripted('{"tool": "runways", "args": {}}')                 # never answers
        result = ap.ask("?", chat=chat, tools=FAKE_TOOLS, max_steps=3)
        self.assertEqual(len(result["calls"]), 3)
        self.assertIn("step limit", result["answer"])

    def test_a_model_that_never_answers_gets_a_clear_message_not_a_crash(self):
        def stuck(messages, temperature=None):
            raise SystemExit("used all max_tokens thinking")
        result = ap.ask("?", chat=stuck, tools=FAKE_TOOLS)
        self.assertIn("stopped without answering", result["answer"])

    def test_the_prompt_lists_every_tool(self):
        self.assertIn("- what_if:", ap.system_prompt(ap.TOOLS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
