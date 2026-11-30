"""
Eval: how good the LLM-written site report is, measured over many runs instead of judged from one.

WHY
  The model's output changes every run (the same prompt gave 0 wrong comparisons once and 3 the next),
  so one report proves little either way. This writes the report N times on the same data and scores
  every run with the project's own checks:
    wrong comparisons     the comparison check's flags          (lower is better)
    unverified numbers    the number check's flags              (lower is better)
    fallbacks             sections written with thinking off    (each is a sign the model struggled)
    failures              runs where no report came back at all
    seconds               time per report
  The mean and range over the runs is the score. Each eval is saved to eval_results.json and the change
  log, so a change (a lesson approved, a different model) shows its effect in numbers.

LIMIT
  It counts only mistakes the checks can see. A vague claim ("relatively distant") scores as fine.

Run:
  python eval_report.py --runs 6 --frozen --label "before lessons"
  NIM_MODEL=<another model> python eval_report.py --runs 5 --label "other model"     (compare models)
  python eval_report.py --runs 8 --frozen --claims --label "claims first"          (see claims.py)
Each run's report is kept in eval_runs/ to read through.
"""

import argparse
import json
import os
import re
import time

import change_log
import claims
import llm
import site_report as sr

RESULTS_FILE = "eval_results.json"
RUNS_DIR = "eval_runs"
# A fixed copy of the screen's results. Comparing two evals on the latest results would mix the change
# being tested with any change in the data since (this happened once: wind columns arrived mid-eval).
FROZEN_DATA = os.path.join("tests", "fixtures", "frozen_eval")
METRICS = ("wrong_comparisons", "unverified_numbers", "fallbacks", "false_claims", "seconds")


def score_run(df, settings, notes, with_claims=False):
    """Write one report and score it. A run that fails entirely is scored as a failure, not dropped."""
    start = time.time()
    extra = {}
    try:
        if with_claims:            # claims.py: comparisons stated as data, checked, then written up
            text, results = claims.write_report(df, settings, notes)
            extra = {"false_claims": sum(holds is False for _, holds, _ in results), "claims": len(results)}
        else:
            text = sr.write_sections(df, settings, notes)
    except SystemExit as e:                # llm.chat gave up: count it, keep evaluating
        return {"failed": str(e), "seconds": round(time.time() - start)}, None
    return {**score_text(text, df, settings, notes), **extra, "seconds": round(time.time() - start)}, text


def score_text(text, df, settings, notes):
    """What the project's checks find in one report."""
    return {"wrong_comparisons": len(sr.wrong_comparisons(text, df)),
            "unverified_numbers": len(sr.unverified_numbers(text, sr.allowed_numbers(df, settings, notes))),
            "fallbacks": text.count(sr.NO_THINKING_NOTE)}


def safe_name(label):
    return "".join(c if c.isalnum() else "_" for c in label)


def rescore(label, frozen=False):
    """
    Score the saved reports of an earlier eval again with today's checks, without calling the LLM.
    When a check improves, past evals are re-measured on the very same reports, so the comparison
    between them stays fair.
    """
    df, settings, notes = sr.load_inputs(FROZEN_DATA if frozen else ".")
    saved = re.compile(rf"^{re.escape(safe_name(label))}_(\d+)\.md$")
    names = [n for n in os.listdir(RUNS_DIR) if saved.match(n)]
    names.sort(key=lambda n: int(saved.match(n).group(1)))          # run 10 after run 9, not after run 1
    runs = []
    for name in names:
        with open(os.path.join(RUNS_DIR, name), encoding="utf-8") as f:
            runs.append(score_text(f.read(), df, settings, notes))
    original = next((r for r in previous_results() if r["label"] == label), {})
    return {"label": f"{label} (re-scored)", "time": time.strftime("%Y-%m-%d %H:%M"),
            "model": original.get("model", llm.DEFAULT_MODEL), "lessons": original.get("lessons", []),
            "data": "frozen snapshot" if frozen else "latest screen run",
            "summary": summarize(runs), "runs": runs}


def summarize(runs):
    """Mean, lowest and highest of each metric over the runs that produced a report."""
    done = [r for r in runs if "failed" not in r]
    out = {"runs": len(runs), "failures": len(runs) - len(done)}
    for m in METRICS:
        values = [r[m] for r in done if m in r]          # re-scored runs have no time
        if values:
            out[m] = {"mean": round(sum(values) / len(values), 2), "min": min(values), "max": max(values)}
    return out


def evaluate(label, n_runs, frozen=False, with_claims=False):
    """`frozen` evaluates on the saved snapshot in tests/fixtures/, so two evals compare like with like."""
    df, settings, notes = sr.load_inputs(FROZEN_DATA if frozen else ".")
    os.makedirs(RUNS_DIR, exist_ok=True)
    runs = []
    for i in range(1, n_runs + 1):
        run, text = score_run(df, settings, notes, with_claims)
        runs.append(run)
        print(f"run {i}/{n_runs}: {run}", flush=True)
        if text:
            with open(os.path.join(RUNS_DIR, f"{safe_name(label)}_{i}.md"), "w", encoding="utf-8") as f:
                f.write(text)
    return {"label": label, "time": time.strftime("%Y-%m-%d %H:%M"), "model": llm.DEFAULT_MODEL,
            "data": "frozen snapshot" if frozen else "latest screen run", "claims_first": with_claims,
            "lessons": sr.approved_lessons(), "summary": summarize(runs), "runs": runs}


def previous_results():
    if not os.path.exists(RESULTS_FILE):
        return []
    with open(RESULTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def save(result):
    """Add the eval to eval_results.json and a one-line summary to the change log."""
    results = previous_results() + [result]   # read BEFORE opening to write: "w" empties the file at once
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    s = result["summary"]
    wrong = s.get("wrong_comparisons", {})
    line = (f"{result['label']}: {wrong.get('mean', '-')} wrong comparisons per report "
            f"(range {wrong.get('min', '-')}-{wrong.get('max', '-')}), "
            f"{s['failures']} failed of {s['runs']} runs; model {result['model']}; "
            f"{len(result['lessons'])} approved lesson(s)")
    change_log.record("eval", line, {"summary": s, "lessons": result["lessons"]})
    print(line)


def main():
    ap = argparse.ArgumentParser(description="Score the LLM-written site report over several runs.")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--label", required=True, help='what this eval measures, e.g. "before lessons"')
    ap.add_argument("--rescore", action="store_true",
                    help="score the saved reports of --label again with today's checks (no LLM calls)")
    ap.add_argument("--frozen", action="store_true",
                    help="use the saved data snapshot, so a before/after pair differs only in your change")
    ap.add_argument("--claims", action="store_true", help="write each report claims-first (claims.py)")
    args = ap.parse_args()
    save(rescore(args.label, args.frozen) if args.rescore
         else evaluate(args.label, args.runs, args.frozen, args.claims))


if __name__ == "__main__":
    main()
