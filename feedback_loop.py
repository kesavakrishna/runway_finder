"""
The feedback loop: every mistake a reviewer catches becomes a permanent test and, once an engineer
approves it, a lesson the report writer follows. (It works on site_report.md, the LLM-written report.)

HOW IT WORKS
  1. A reviewer flags a sentence and says why it's wrong:
       python feedback_loop.py add "<the sentence>" "<why it's wrong>"
     The sentence is saved in feedback.json with a copy of the data it was written from, so it can be
     re-checked forever, even after the screen's results change.
  2. The code diagnoses it:
       python feedback_loop.py review
     - Would an existing check catch it (the number check or the comparison check)? Then there's
       nothing new to learn: the checks already cover it, and it stays as a regression test.
     - If not, the LLM names the kind of mistake (from a fixed list) and proposes ONE general lesson
       for the report writer. The harness rejects a lesson with numbers in it (a lesson must be
       general, not about one report), one that's too long, or one in an unknown category.
     Results go to feedback_report.md.
  3. An engineer decides:
       python feedback_loop.py approve L1      (or: reject L1)
     Only approved lessons reach the report writer's prompt (site_report.py reads lessons.json).

WHY THE GATE
  A system that rewrites its own rules unchecked can learn the wrong thing. Here nothing changes the
  report writer without a person's yes, and tests/test_feedback_loop.py re-checks every flagged
  sentence on every test run: a mistake a check caught once must stay caught.
"""

import argparse
import json
import os
import re
from datetime import datetime

import pandas as pd

import change_log
import site_report as sr
from agent_tuner import parse_json

FEEDBACK_FILE = "feedback.json"
LESSONS_FILE = sr.LESSONS_FILE
REPORT_FILE = "feedback_report.md"
CATEGORIES = ("wrong comparison", "wrong scope", "vague or unsupported claim", "invented number",
              "missing caveat", "other")
MAX_LESSON_CHARS = 300        # one sentence: a long lesson is usually several lessons, or a rewrite
LESSON_TEMPERATURE = 0.2

LESSON_PROMPT = """An engineer flagged this sentence in an LLM-written airstrip site report as wrong.

Sentence: {sentence}
Engineer's reason: {why}
The site data the report was written from (CSV):
{table}

1. Pick the kind of mistake, exactly one of: {categories}.
2. Write ONE short, general lesson (one sentence, no numbers, no site ranks) that would stop a report
   writer from making this kind of mistake again.
Reply with ONLY JSON: {{"category": "...", "explanation": "<one sentence>", "lesson": "..."}}"""


# ============================================================================= THE FILES
def read(path, key):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)[key]


def write(path, key, items):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({key: items}, f, indent=1, default=float)


def add(sentence, why, path=FEEDBACK_FILE, sites=None, settings=None):
    """Save one flagged sentence with a snapshot of the data it was written from. Returns its id."""
    import project_data as pdata
    sites = pdata.load("sites") if sites is None else sites
    settings = pdata.load("run_settings") if settings is None else settings
    feedback = read(path, "feedback")
    entry = {"id": f"F{len(feedback) + 1}", "added": datetime.now().strftime("%Y-%m-%d %H:%M"),
             "sentence": sentence, "why": why, "sites": sites.to_dict("records"), "settings": settings,
             "diagnosis": None}
    write(path, "feedback", feedback + [entry])
    change_log.record("feedback", f"{entry['id']} flagged: \"{sentence}\" ({why})", {"feedback": entry["id"]})
    return entry["id"]


# ============================================================================= DIAGNOSIS
def caught_by(entry):
    """Which existing checks flag this sentence, using the data it was written from."""
    df = pd.DataFrame(entry["sites"])
    checks = []
    if sr.unverified_numbers(entry["sentence"], sr.allowed_numbers(df, entry["settings"])):
        checks.append("number check")
    if sr.wrong_comparisons(entry["sentence"], df):
        checks.append("comparison check")
    return checks


def lesson_problem(data):
    """Why the harness rejects the LLM's proposal, or None if it passes."""
    if not isinstance(data, dict):
        return "the reply wasn't the JSON asked for"
    lesson = data.get("lesson")
    if data.get("category") not in CATEGORIES:
        return f"unknown category {data.get('category')!r}"
    if not isinstance(lesson, str) or not lesson.strip():
        return "no lesson given"
    if len(lesson) > MAX_LESSON_CHARS:
        return f"lesson longer than {MAX_LESSON_CHARS} characters"
    if re.search(r"\d", lesson):
        return "lesson contains numbers, so it's about one report rather than a general rule"
    return None


def propose_lesson(entry, chat):
    """Ask the LLM what kind of mistake this is, and for one lesson. Returns (diagnosis fields, lesson)."""
    table = pd.DataFrame(entry["sites"]).to_csv(index=False)
    prompt = LESSON_PROMPT.format(sentence=entry["sentence"], why=entry["why"], table=table,
                                  categories=", ".join(CATEGORIES))
    # Thinking off: naming a category and writing one sentence is a simple job, and this way it's
    # fast and can't run out of room. The harness checks the reply either way (lesson_problem).
    reply = chat([{"role": "user", "content": prompt}], temperature=LESSON_TEMPERATURE, thinking=False)
    data = parse_json(reply)
    problem = lesson_problem(data)
    if problem:
        return {"note": f"LLM proposal rejected: {problem}"}, None
    fields = {"category": data["category"], "explanation": str(data.get("explanation", ""))}
    return fields, data["lesson"].strip()


def review(chat=None, feedback_path=FEEDBACK_FILE, lessons_path=LESSONS_FILE, report_path=REPORT_FILE):
    """Diagnose every flagged sentence that hasn't been diagnosed yet, then write feedback_report.md."""
    feedback, lessons = read(feedback_path, "feedback"), read(lessons_path, "lessons")
    for entry in feedback:
        if entry["diagnosis"] is not None:
            continue
        checks = caught_by(entry)
        diagnosis = {"caught_by": checks}
        if not checks:
            if chat is None:
                import llm
                chat = llm.chat
            fields, text = propose_lesson(entry, chat)
            diagnosis.update(fields)
            if text:
                lesson = {"id": f"L{len(lessons) + 1}", "text": text, "category": fields["category"],
                          "from": entry["id"], "status": "proposed"}
                lessons.append(lesson)
                diagnosis["lesson"] = lesson["id"]
                change_log.record("lesson proposed", f"{lesson['id']} proposed from {entry['id']}: {text}",
                                  {"lesson": lesson["id"], "feedback": entry["id"],
                                   "category": fields["category"]}, by="LLM")
        entry["diagnosis"] = diagnosis
    write(feedback_path, "feedback", feedback)
    write(lessons_path, "lessons", lessons)
    write_report(feedback, lessons, report_path)
    return feedback, lessons


def decide(lesson_id, status, path=LESSONS_FILE, by="engineer"):
    """An engineer's decision on a proposed lesson: 'approved' or 'rejected'. Logged either way."""
    lessons = read(path, "lessons")
    match = [x for x in lessons if x["id"] == lesson_id]
    if not match:
        raise SystemExit(f"No lesson {lesson_id}. Lessons: {', '.join(x['id'] for x in lessons) or 'none'}")
    before = match[0]["status"]
    match[0]["status"] = status
    write(path, "lessons", lessons)
    effect = ("the report writer now follows it" if status == "approved"
              else "the report writer won't use it")
    change_log.record(f"lesson {status}", f"{lesson_id} {status}: {effect}. \"{match[0]['text']}\"",
                      {"lesson": lesson_id, "was": before, "now": status}, by=by)


# ============================================================================= REPORT AND COMMANDS
def write_report(feedback, lessons, path=REPORT_FILE):
    by_id = {x["id"]: x for x in lessons}
    rows = []
    for e in feedback:
        d = e["diagnosis"] or {}
        lesson = by_id.get(d.get("lesson"))
        outcome = (f"caught by the {' and '.join(d['caught_by'])}" if d.get("caught_by")
                   else f"not caught; {d.get('category', '?')}")
        learned = f"{lesson['id']} ({lesson['status']}): {lesson['text']}" if lesson else d.get("note", "-")
        rows.append(f"| {e['id']} | {e['sentence']} | {e['why']} | {outcome} | {learned} |")
    lines = ["# Feedback loop", "",
             "Sentences a reviewer flagged in the LLM-written site report, whether an existing check "
             "catches each one, and the lesson proposed for the ones no check catches. A lesson reaches "
             "the report writer only once an engineer approves it.", "",
             "| Id | Flagged sentence | Why it's wrong | Diagnosis | Lesson |",
             "|---|---|---|---|---|"] + rows
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Turn reviewer feedback into tests and approved lessons.")
    sub = ap.add_subparsers(dest="command", required=True)
    flag = sub.add_parser("add", help="flag a sentence")
    flag.add_argument("sentence")
    flag.add_argument("why")
    sub.add_parser("review", help="diagnose new feedback and propose lessons")
    for name in ("approve", "reject"):
        sub.add_parser(name, help=f"{name} a proposed lesson").add_argument("lesson_id")
    args = ap.parse_args()
    if args.command == "add":
        print("Saved", add(args.sentence, args.why), "- run `python feedback_loop.py review` next")
    elif args.command == "review":
        feedback, lessons = review()
        pending = [x["id"] for x in lessons if x["status"] == "proposed"]
        waiting = ", ".join(pending) or "none"
        print(f"Reviewed {len(feedback)} item(s); lessons waiting for approval: {waiting}. See {REPORT_FILE}")
    else:
        decide(args.lesson_id, "approved" if args.command == "approve" else "rejected")
        print(f"{args.lesson_id} {args.command}d")


if __name__ == "__main__":
    main()
