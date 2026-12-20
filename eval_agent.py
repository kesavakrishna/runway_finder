"""
Eval: how often the "ask the project" agent gets the right answer, on questions with known answers.

Each question comes with the facts a correct answer must contain, worked out by the code from the data
at eval time (so they stay right when the data changes). An answer passes if it contains every one;
the agent's own number and comparison checks must also pass. Results go to eval_agent_results.json and the change log.

LIMIT
  "Contains the fact" is a simple test: an answer that names rank 14 for the wrong reason still passes,
  and a right answer worded oddly ("fourteenth") fails. Read the failures, don't just count them.

Run:
  python eval_agent.py
"""

import json
import os
import time

import ask_project
import change_log
import llm
import project_data as pdata
import site_report as sr

RESULTS_FILE = "eval_agent_results.json"


def row_at(df, col, lowest=True):
    return df.loc[df[col].idxmin() if lowest else df[col].idxmax()]


def questions():
    """(question, facts a right answer must contain[, a tool it must call]), facts from today's data."""
    df = pdata.load("sites")
    closest, lowest, flattest_grade = (row_at(df, "nearest_turbine_m"), row_at(df, "elevation_m"),
                                       row_at(df, "end_to_end_grade_pct"))
    rough = [str(r) for r in df.loc[df["ground_check"] == "rough", "rank"]]
    best = df.iloc[0]
    val = ask_project.tool_validation()
    return [
        ("How many candidate sites did the screen find?", [str(len(df))]),
        ("Which site is closest to a wind turbine, and how far is it?",
         [str(closest["rank"]), f"{closest['nearest_turbine_m']:g}"]),
        ("Which site sits at the lowest elevation?", [str(lowest["rank"])]),
        ("Which site has the smallest end-to-end grade?", [str(flattest_grade["rank"])]),
        ("Which sites did the bare-earth ground check flag as rough?", rough),
        ("What soil lies under most of site 1, and does the soil check call it dry or wet?",
         [best["soil_main"], best["soil_check"]]),
        ("Which requirement sets the minimum distance between a site and a turbine?", ["REQ-005"]),
        ("How many of the real runways did the screen accept after the flatness fix, terrain only?",
         [str(val["after"]["runways_accepted_terrain_only"])]),
        # A fact check alone can't judge this one: a wrong answer ("REQ-005 still passes") names REQ-005
        # too. So it must also have run the real screen with what_if.
        ("If the minimum turbine clearance were lowered to 500 m, which requirement would the run fail?",
         ["REQ-005"], "what_if"),
    ]


def run_one(question, facts, needs_tool=None):
    start = time.time()
    result = ask_project.ask(question)
    # "1,006" and "1006" both count, and REQ-005 written with a non-breaking hyphen is still REQ-005
    answer = sr.plain(result["answer"]).replace(",", "")
    missing = [f for f in facts if f.replace(",", "") not in answer]
    tools = [c["tool"] for c in result["calls"]]
    if needs_tool and needs_tool not in tools:
        missing.append(f"(never called {needs_tool})")
    flagged = result["unverified_numbers"] or result["wrong_comparisons"]
    return {"question": question, "expected": facts, "answer": result["answer"], "missing": missing,
            "unverified_numbers": len(result["unverified_numbers"]),
            "wrong_comparisons": len(result["wrong_comparisons"]), "tools": tools,
            "seconds": round(time.time() - start), "passed": not (missing or flagged)}


def main():
    runs = []
    for q, facts, *needs_tool in questions():
        runs.append(run_one(q, facts, *needs_tool))
        r = runs[-1]
        print(f"{'PASS' if r['passed'] else 'FAIL'} ({r['seconds']} s, tools {r['tools']}): {q}"
              + (f"  missing {r['missing']}" if r["missing"] else ""), flush=True)
    passed = sum(r["passed"] for r in runs)
    result = {"time": time.strftime("%Y-%m-%d %H:%M"), "model": llm.DEFAULT_MODEL,
              "passed": passed, "total": len(runs), "runs": runs}
    results = []
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, encoding="utf-8") as f:
            results = json.load(f)
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results + [result], f, indent=1)
    line = f"ask agent: {passed}/{len(runs)} questions answered right; model {llm.DEFAULT_MODEL}"
    change_log.record("eval", line, {"failed": [r["question"] for r in runs if not r["passed"]]})
    print(line)


if __name__ == "__main__":
    main()
