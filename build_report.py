"""
Combine the latest outputs of every step into one Markdown file: project_report.md.
(Runs automatically as the last step of run_all.py; you can also run it on its own.)

It doesn't compute or ask the LLM anything new. It reads the files each step already wrote and
puts them in one place, in the pipeline's order:
  - an "at a glance" table: one line per step, with its headline result
  - 1. the GIS screen's settings, sites and map, with each site's ground check
                                                        (run_settings.json, windrunner_candidates.csv/.png)
  - 2. the LLM-written site report                      (site_report.md)
  - 3. the agent's trials and pick, and whether the pick meets the requirements
                                                        (agent_summary.md, agent_trace.json, agent_best_sites.png)
  - 4. the digital thread report                        (thread_report.md, traceability.csv, test_cases.json)
  - 5. the surrogate model report                       (surrogate_report.md, surrogate_trends.png)
  - 6. the validation against real runways               (validation_report.md, validation_*.csv)
  - caveats that apply across the project
Each section says which file it came from and when that file was produced, so stale results are
easy to spot. A step that hasn't been run yet shows a note instead of failing the whole report.

Run:
  python build_report.py
"""

import json
import os
import re
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = "project_report.md"


# ============================================================================= SMALL HELPERS
def path(name):
    return os.path.join(HERE, name)


def exists(name):
    return os.path.exists(path(name))


def read(name):
    with open(path(name), encoding="utf-8") as f:
        return f.read()


def produced(name):
    """When a file was last written, e.g. '2026-11-05 10:12'."""
    return datetime.fromtimestamp(os.path.getmtime(path(name))).strftime("%Y-%m-%d %H:%M")


def source_note(*names):
    """A one-line note saying which files a section came from, and when each was produced."""
    return "_From " + ", ".join(f"`{n}` ({produced(n)})" for n in names if exists(n)) + "._"


def missing(name, command):
    return f"_Not available yet: `{name}` doesn't exist. Run `{command}` to produce it._"


def embed(name, levels=2):
    """
    Another report's Markdown, ready to sit inside this one: its own top title is dropped (this
    report's section heading replaces it), and every heading is pushed down `levels` levels, so its
    "## Summary" becomes "#### Summary" and nests under this report's section instead of competing with it.
    Lines inside ``` code blocks are left alone, since a "#" there isn't a heading.
    """
    lines = read(name).splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    out, in_code = [], False
    for line in lines:
        if line.startswith("```"):
            in_code = not in_code
        if not in_code and re.match(r"#{1,6} ", line):
            line = "#" * levels + line
        out.append(line)
    return "\n".join(out).strip()


def table(header, rows):
    """A Markdown table from a header list and a list of row lists."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


# ============================================================================= AT A GLANCE
# One headline per step, read from that step's own output files. Each is wrapped in try/except by
# glance(): if a file is missing or in an unexpected shape, that one cell says so and the rest of the
# report is still built.
def gis_headline():
    s = json.loads(read("run_settings.json"))
    line = (f"{s['n_sites']} sites; mean slope {s.get('best_mean_slope_pct', '-')} to "
            f"{s.get('worst_mean_slope_pct', '-')}%; {s['skipped_for_blocked_approach']} spots rejected "
            f"for a blocked approach")
    return (line + check_note("ground_check", "ground check") + check_note("soil_check", "soil check")
            + check_note("soil_strength", "soil strength") + check_note("soil_subgrade", "subgrade")
            + check_note("road_check", "road check")
            + check_note("land_check", "land") + check_note("airspace_check", "airspace")
            + check_note("flood_check", "flood zone") + check_note("wetlands", "wetlands"))


def check_note(column, name):
    """'; ground check: 11 flat, 4 rough' when that check has run on the sites, else ''."""
    import pandas as pd
    if not exists("windrunner_candidates.csv"):
        return ""
    df = pd.read_csv(path("windrunner_candidates.csv"))
    if column not in df:
        return ""
    counts = df[column].value_counts()
    return f"; {name}: " + ", ".join(f"{n} {verdict}" for verdict, n in counts.items())


def validation_headline():
    """Check 1 (real runways accepted, terrain only) and check 2 (picks as flat as a real runway)."""
    import pandas as pd
    from ground_check import RUNWAY_YARDSTICK, as_flat_as_runways
    runways = pd.read_csv(path("validation_runways.csv"))
    runways = runways[runways["tested"]]
    picks = pd.read_csv(path("validation_picks.csv")).dropna(subset=["flatness.median_slope_pct"])

    def flat_share(option):
        rows = picks[picks["option"] == option]
        flat = sum(as_flat_as_runways({"median_slope_pct": r["flatness.median_slope_pct"],
                                       "p95_slope_pct": r["flatness.p95_slope_pct"]}, RUNWAY_YARDSTICK)
                   for _, r in rows.iterrows())
        return f"{flat}/{len(rows)}"
    accepted = {o: int(runways[f"options.{o}.terrain_ok"].sum()) for o in ("before", "after")}
    return (f"real runways accepted: {accepted['before']}/{len(runways)} before the fix, "
            f"{accepted['after']}/{len(runways)} after{held_out_note()}; picks as flat as a real runway: "
            f"{flat_share('before')} before, {flat_share('after')} after")


def held_out_note():
    """The same check on runways the fix was never tuned on, if validate.py has made them."""
    import pandas as pd
    if not exists("validation_heldout.csv"):
        return ""
    held = pd.read_csv(path("validation_heldout.csv"))
    held = held[held["tested"]]
    return f" (held-out runways: {int(held['options.after.terrain_ok'].sum())}/{len(held)} after)"


def site_report_headline():
    check = read("site_report.md").split("## Number check")[-1]
    numbers, _, comparisons = check.partition("## Comparison check")
    if "Every number" in numbers:
        line = "written by the LLM; number check passed"
    else:
        n = re.search(r"(\d+) number\(s\)", numbers)
        line = f"written by the LLM; number check flagged {n.group(1) if n else 'some'} number(s) for review"
    wrong = re.search(r"(\d+) comparison\(s\)", comparisons)
    if wrong:
        line += f"; comparison check flagged {wrong.group(1)} wrong comparison(s)"
    elif comparisons:
        line += "; comparison check passed"
    return line


def agent_headline():
    """The agent's pick, and whether it meets the requirements. The check is redone here by the digital
    thread (not read from the log), so it also works on logs from before the agent did its own check."""
    import digital_thread as dt     # imported here so the rest of the report doesn't need the GIS libraries
    trace = json.loads(read("agent_trace.json"))
    best = trace["final"]["best_trial"]
    trial = trace["trials"][best]
    check = dt.check_run(dt.load_model(path(dt.MODEL_FILE)), trial["settings"], trial["sites"])
    failed = [rid for rid, (status, _) in check.items() if status == "FAIL"]
    if not trial["sites"]:
        verdict = "no sites to check against the requirements"
    elif failed:
        verdict = f"**the pick fails {', '.join(failed)}**"
    else:
        verdict = "the pick meets every modeled requirement"
    return f"{len(trace['trials'])} trials; picked trial {best} ({trial['stats']['n_sites']} sites); {verdict}"


def thread_headline():
    import pandas as pd
    rows = pd.read_csv(path("traceability.csv"))
    ok = int((rows["status"] == "OK").sum())
    attention = [f"{r.requirement} ({r.status})" for r in rows.itertuples() if r.status != "OK"]
    tests = json.loads(read("test_cases.json"))["tests"]
    n_llm = sum(t.get("source", "").startswith("llm") for t in tests)
    llm = f"{n_llm} LLM-drafted tests accepted" if n_llm else "rules only, no LLM"
    return f"{ok} of {len(rows)} requirements OK; needs attention: {', '.join(attention) or 'none'}; {llm}"


def surrogate_headline():
    text = read("surrogate_report.md")
    acc = re.search(r"R² ([\d.]+) and is off by ([\d.]+) sites", text)
    top = re.search(r"\*\*(.+?) matters most", text)
    runs = re.search(r"(\d+) runs of the real screen", text)
    return (f"trained on {runs.group(1) if runs else '?'} real runs; R² {acc.group(1)}, off by "
            f"{acc.group(2)} sites on average; {top.group(1) if top else '?'} matters most")


def glance(headline, needs):
    """Run one headline function; return a short note instead if its files are missing or unreadable."""
    if not all(exists(n) for n in needs):
        return "not run yet"
    try:
        return headline()
    except Exception as e:  # an unexpected file shape shouldn't sink the whole report
        return f"see below (couldn't summarize: {type(e).__name__})"


# ============================================================================= THE SECTIONS
def gis_section():
    if not exists("windrunner_candidates.csv"):
        return missing("windrunner_candidates.csv", "python windrunner_strip_finder.py")
    import pandas as pd
    parts = [source_note("run_settings.json", "windrunner_candidates.csv", "windrunner_candidates.png"), ""]
    if exists("run_settings.json"):
        s = json.loads(read("run_settings.json"))
        parts += ["**Settings used:**", "",
                  table(["Setting", "Value"], [[k, f"{v:g}"] for k, v in s["settings"].items()]), "",
                  f"{s['suitable_area_pct']}% of the area is flat and open enough; a runway fits around "
                  f"{s['strip_center_pixels']:,} possible center points; {s['skipped_for_blocked_approach']} "
                  f"spots were rejected because a turbine blocked the approach.", ""]
    df = pd.read_csv(path("windrunner_candidates.csv"))
    ground = df["ground_check"] if "ground_check" in df else ["not run"] * len(df)
    soil = df["soil_check"] if "soil_check" in df else ["not run"] * len(df)
    rows = [[r.rank, r.approx_runway, f"{r.true_heading_deg:g}°", r.mean_slope_pct, r.end_to_end_grade_pct,
             f"{r.elevation_m:,}", f"{r.nearest_turbine_m:,}", r.part77_penetrations,
             "**rough**" if g == "rough" else g, "**wet**" if wet == "wet" else wet,
             f"{r.lat:.5f}, {r.lon:.5f}"]
            for r, g, wet in zip(df.itertuples(), ground, soil)]
    parts += ["**Candidate sites** (ranked by flatness; the ground check re-measures each one with USGS "
              "bare-earth data, see `ground_check.py`; the soil check asks the USDA soil survey whether it "
              "floods, see `soil.py`):", "",
              table(["Rank", "Runway", "Heading", "Mean slope %", "End-to-end grade %", "Elevation m",
                     "Nearest turbine m", "Blocking turbines", "Ground check", "Soil check", "Lat, lon"], rows), ""]
    if exists("windrunner_candidates.png"):
        parts += ["![Candidate sites](windrunner_candidates.png)", "",
                  "_Cyan: candidate runways, numbered by flatness. Black dots: turbines. Light orange: anywhere "
                  "a strip fits._"]
    return "\n".join(parts)


def site_report_section():
    if not exists("site_report.md"):
        return missing("site_report.md", "python site_report.py")
    return "\n".join([
        source_note("site_report.md"), "",
        "> Written by the LLM from the table above. The number check at the end confirms every number exists "
        "in the data, but not that each sentence uses it correctly (e.g. which site is steepest), so read the "
        "comparisons critically.", "",
        embed("site_report.md")])


def agent_section():
    if not exists("agent_summary.md"):
        return missing("agent_summary.md", "python agent_tuner.py")
    parts = [source_note("agent_summary.md", "agent_trace.json", "agent_best_sites.png"), "",
             "> The LLM chose each trial's settings, within ranges taken from the requirements; the code ran "
             "every trial and computed every number, and the digital thread checked the pick against the "
             "requirements. The full log is in `agent_trace.json`.", "",
             embed("agent_summary.md")]
    if exists("agent_best_sites.png"):
        parts += ["", "![Sites from the agent's pick](agent_best_sites.png)"]
    return "\n".join(parts)


def thread_section():
    if not exists("thread_report.md"):
        return missing("thread_report.md", "python digital_thread.py")
    return "\n".join([
        source_note("thread_report.md", "traceability.csv", "test_cases.json"), "",
        "> Most PASS results confirm the model's numbers really reached the screen, since the screen already "
        "filters by them. REQ-003 (end-to-end grade) is the one independent check: it's measured after the "
        "screen runs.", "",
        embed("thread_report.md")])


def validation_section():
    if not exists("validation_report.md"):
        return missing("validation_report.md", "python validate.py")
    note = source_note("validation_report.md", "validation_runways.csv", "validation_heldout.csv",
                       "validation_picks.csv")
    return "\n".join([note, "", embed("validation_report.md")])


def evals_section():
    """The LLM evals (eval_report.py) and the most recent decisions in the change log."""
    parts = []
    if exists("eval_results.json"):
        rows = []
        for r in json.loads(read("eval_results.json")):
            s = r["summary"]
            wrong = s.get("wrong_comparisons", {})
            rows.append([r["label"], r["model"].split("/")[-1], r.get("data", "-"),
                         f"{wrong.get('mean', '-')} ({wrong.get('min', '-')}-{wrong.get('max', '-')})",
                         f"{s['failures']}/{s['runs']}"])
        parts += [source_note("eval_results.json"), "",
                  "Each eval writes the site report several times and scores every run with the project's "
                  "own checks. Rows marked (re-scored) are the same saved reports, scored again after the "
                  "checks improved.", "",
                  table(["Eval", "Model", "Data", "Wrong comparisons per report (range)", "Failed runs"],
                        rows), ""]
    if exists("change_log.jsonl"):
        import change_log
        recent = list(reversed(change_log.entries(path(change_log.LOG_FILE))))[:RECENT_CHANGES]
        parts += ["**Recent decisions** (newest first; every one is in `change_log.jsonl`):", ""]
        parts += [f"- {e['time']}, {e['kind']}, by {e['by']}: {e['summary']}" for e in recent]
    if not parts:
        return missing("eval_results.json", 'python eval_report.py --runs 6 --label "baseline"')
    return "\n".join(parts)


RECENT_CHANGES = 8      # how many change log entries the combined report shows


def surrogate_section():
    if not exists("surrogate_report.md"):
        return missing("surrogate_report.md", "python surrogate_model.py")
    return "\n".join([source_note("surrogate_report.md", "surrogate_runs.csv", "surrogate_trends.png"), "",
                      embed("surrogate_report.md")])


CAVEATS = """\
- **A screening tool, not engineering.** 30 m elevation data, a simplified approach surface, a soil map
  and public maps of roads, land, airspace, flood zones and wetlands that miss things. Every site needs a
  proper survey.
- **Validated on a small sample.** 35 real runways and one study area. The flatness fix was chosen on
  those same runways, and the ground check flags sites the screen's 30 m data can't judge.
- **LLM text is checked for invented numbers, not for reasoning.** The site report and the agent's
  explanations can still compare things wrongly; an engineer reviews them.
- **The agent is only as good as its goal and feedback.** It can't choose settings outside what the
  requirements allow, but it can spend rounds on small, unhelpful changes.
- **The digital thread uses stand-ins.** `requirements.json` stands in for Jama and the `.sysml` file for a
  SysML tool such as Genesys; there's no CAD or PLM link yet.
- **The surrogate model estimates.** It's least accurate where it saw few examples (large site counts and
  the default operating point), so decisions use real runs."""


# ============================================================================= MAIN
def build():
    """Assemble the whole report as one string."""
    glance_rows = [
        ["1. GIS screen", "finds flat, open runway sites near the turbines",
         glance(gis_headline, ["run_settings.json"])],
        ["2. Site report (LLM)", "the LLM writes an engineer-facing report; the code checks its numbers",
         glance(site_report_headline, ["site_report.md"])],
        ["3. Agent tuner (LLM)", "the LLM proposes settings; the code runs each trial",
         glance(agent_headline, ["agent_trace.json"])],
        ["4. Digital thread", "requirements -> model -> screen -> verification -> tests -> traceability",
         glance(thread_headline, ["traceability.csv", "test_cases.json"])],
        ["5. Surrogate model (ML)", "a fast ML estimate of the screen, trained on its real runs",
         glance(surrogate_headline, ["surrogate_report.md"])],
        ["6. Validation", "the screen against real runways, and its picks against bare-earth heights",
         glance(validation_headline, ["validation_runways.csv", "validation_picks.csv"])],
    ]
    L = ["# WindRunner airstrip screen: project report", "",
         f"_Built {datetime.now().strftime('%Y-%m-%d %H:%M')} by `build_report.py` from the latest output of each "
         "step. The requirements and system model are illustrative, written for this demo; they are not Radia data._",
         "",
         "A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near the wind farms "
         "around Limon, Colorado; an LLM layer that writes about the results and tunes the screen; a small digital "
         "thread connecting requirements and a system model to the screen; and a machine-learning surrogate model "
         "trained on the screen's own runs.", "",
         "## At a glance", "",
         table(["Step", "What it does", "Latest result"], glance_rows), "",
         "**The rule throughout:** the code computes every number; the LLM proposes, drafts and explains; the "
         "harness checks the LLM's work; an engineer approves anything that changes a requirement.", "",
         "## 1. GIS screen: candidate sites", "", gis_section(), "",
         "## 2. Site report (written by the LLM)", "", site_report_section(), "",
         "## 3. Agent tuner (the LLM tunes the settings)", "", agent_section(), "",
         "## 4. Digital thread: requirements to verification", "", thread_section(), "",
         "## 5. Surrogate model (machine learning on the screen's runs)", "", surrogate_section(), "",
         "## 6. Validation against the real world", "", validation_section(), "",
         "## 7. Evals and decisions", "", evals_section(), "",
         "## Caveats across the project", "", CAVEATS, ""]
    return "\n".join(L)


def main():
    with open(path(OUT), "w", encoding="utf-8") as f:
        f.write(build())
    print("Saved", OUT)


if __name__ == "__main__":
    main()
