"""
A small AI agent that tunes the airstrip screen toward a goal written in plain English.
(Run order: step 4 in README.md.)

WHAT MAKES IT AN "AGENT"
  site_report.py makes ONE call: data in, report out. Here the model works in a LOOP:
      decide (pick settings) -> act (the code runs the real analysis) -> observe (read the results)
      -> decide again
  The model never runs anything or computes any results itself. It only chooses what to try next.
  It tunes the SETTINGS (the knobs); the data itself (maps, turbines) never changes.

WHAT IS A HARNESS?
  The model can only do one thing: read text and write text. It can't run code, open files, see the
  maps, or remember anything between calls. The HARNESS is all the ordinary code around it that does
  everything else, like a test stand around an engine: the engine makes the power, and the stand
  feeds it, measures it, and shuts it down if something goes wrong. In this file the harness:
    1. builds what the model sees        SYSTEM, the goal, summarize_trial()
    2. calls the model                   chat()
    3. reads its reply                   parse_json()
    4. checks and corrects it            clamp_settings() within requirement_limits(), the repeat check
    5. does the actual work              w.run(): the real analysis, the agent's one "tool"
    6. feeds the results back            the trial history in the next message
    7. decides when to stop              the rounds limit, the final-pick check and fallback
    8. keeps a record                    agent_trace.json, and the requirements check of the pick
  The model's whole contribution is short JSON replies; everything else in this file is harness.
  "Agent" usually means the model and its harness together: the model brings the judgement, and the
  harness makes the system safe and reliable even though the model isn't.

HOW IT WORKS (one "trial" per round)
  1. The code runs the analysis once with default settings (trial 0, the baseline).
  2. The model sees the goal, the allowed range for each setting, and the results of every trial so far.
  3. It replies with JSON: its reasoning plus the settings to try next.
  4. The code checks the reply (the guardrails below), runs the analysis with those settings,
     and adds the results to the history.
  5. After the last round, the model picks the best trial and explains why. The code confirms the
     pick is a real trial, then saves that trial's map and table.

THE GUARDRAILS (the code around the model, called the "harness", never trusts its reply blindly)
  - Format:   the reply must contain valid JSON in the required shape, or the round is skipped.
  - Ranges:   each setting is forced into its allowed range; unknown settings are ignored. The ranges
              come from the REQUIREMENTS in the system model (requirement_limits()), so the agent can
              never choose a setting looser than a requirement allows.
  - Repeats:  settings identical to an earlier trial are rejected.
  - The pick: the final choice must be a real trial number, or the code falls back to the most sites.
  - The check: the digital thread checks the picked trial against every modeled requirement, and
              the result goes in agent_summary.md.
  - The log:  every trial is saved to agent_trace.json so a person can check what the agent did.

WHY THE RANGES COME FROM THE MODEL
  They used to be typed in by hand here, and the turbine clearance allowed 500 m when REQ-005 requires
  1,000 m. The agent used that room: it picked a trial where 4 of its 6 sites were 516-845 m from a
  turbine. The guardrails were obeyed; they were just wrong. It's the same drift the digital thread
  catches between the model and the requirement text, so the fix is the same: read the numbers from
  the model instead of copying them.

WHAT THE MODEL SEES: only short text summaries (settings, site count, slopes, turbine distances).
It never sees the maps or the data.

Run:
  python agent_tuner.py
  python agent_tuner.py --rounds 8 --goal "Find at least 8 sites, all within 5 km of a turbine."
"""

import argparse
import json
import re

import digital_thread as dt
import llm
import windrunner_strip_finder as w

# The goal is plain English: the model reads it, the code doesn't. Note that the code never checks
# whether the goal was met; the model judges that from the trial results.
DEFAULT_GOAL = ("Find at least 6 distinct candidate sites. Every site should have an average slope under "
                "1.0% and an end-to-end grade under 1.0%. Prefer sites closer to the turbines. "
                "Never accept a slope limit above 2.0%.")
DEFAULT_ROUNDS = 6           # trials the agent may propose after the baseline
EXPLORE_TEMPERATURE = 0.4    # a little randomness while proposing trials, so it explores
PICK_TEMPERATURE = 0.1       # low randomness for the final pick: we want a careful answer
SITES_SHOWN = 3              # how many of each trial's top sites the model gets to read

# The widest range worth trying for each setting: the screen's own sensible limits. Only these 4
# settings can be changed; top_n and strip_length_m are not the agent's to touch.
# The agent doesn't get all of this: requirement_limits() narrows it to what the requirements allow.
# (surrogate_model.py samples the full range, since its job is to map the whole space, not pick a design.)
BOUNDS = {
    "max_slope_pct": (0.8, 2.0),
    "min_separation_m": (2000, 10000),
    "max_dist_to_turbine_m": (3000, 20000),
    "min_turbine_clearance_m": (500, 3000),
}

# What each setting does, in the words the model sees.
SETTING_HELP = {
    "max_slope_pct": "per-pixel slope limit. Higher finds more sites but rougher ground.",
    "min_separation_m": "minimum distance between reported sites. Lower allows more, closer sites.",
    "max_dist_to_turbine_m": "how far from the wind farm a site may be.",
    "min_turbine_clearance_m": "how close to a turbine a site may be.",
}

# The system message: the model's role, what each setting does, how to experiment, and the exact
# reply format. Showing an example of the JSON makes it much more likely to reply in that shape.
# {ranges} is filled in by system_prompt() with the actual limits from the requirements.
SYSTEM = """You are tuning a GIS screening tool that finds places for a 1,830 m airstrip near wind farms.
You choose settings; the harness runs the real analysis and reports the results. You never compute
results yourself.

Settings you can change, with their allowed ranges:
{ranges}

Change one or two settings per trial so you can tell what caused each effect.
Reply with ONLY a JSON object, no other text, in this exact shape:
{"reasoning": "<one or two sentences>", "settings": {"max_slope_pct": 1.5, "min_separation_m": 5000,
 "max_dist_to_turbine_m": 10000, "min_turbine_clearance_m": 1000}}
"""


# ============================================================================= GUARDRAILS
def requirement_limits(bounds=BOUNDS, model=None):
    """
    The agent's actual allowed ranges: BOUNDS, narrowed by the requirements in the system model.
    Returns (limits, sources), e.g.
      limits   {"max_slope_pct": (0.8, 1.5), "min_turbine_clearance_m": (1000, 3000), ...}
      sources  {"max_slope_pct": "REQ-002 (strip.maxPointGradePct <= 1.5)", ...}
    It uses the same wiring the digital thread uses to set up the screen (dt.derive_settings), so
    change a requirement in the .sysml file and the agent's limits change with it.
      a "<=" requirement is a maximum: it lowers the top of the range   (slope limit at most 1.5%)
      a ">=" requirement is a minimum: it raises the bottom of the range (clearance at least 1,000 m)
    A setting no requirement mentions (min_separation_m) keeps its BOUNDS range. If a requirement
    falls outside BOUNDS entirely, the requirement wins.
    """
    model = model if model is not None else dt.load_model()
    # e.g. {"min_turbine_clearance_m": 1000} and {"min_turbine_clearance_m": "REQ-005"}
    req_values, provenance = dt.derive_settings(model)
    limits, sources = dict(bounds), {}
    for key, (lo, hi) in bounds.items():
        rid = provenance.get(key)
        if rid is None:
            continue
        con, v = model[rid]["constraint"], req_values[key]
        if con["op"] in ("<=", "<"):
            hi = min(hi, v)
            lo = min(lo, hi)
        else:
            lo = max(lo, v)
            hi = max(hi, lo)
        limits[key] = (lo, hi)
        sources[key] = f"{rid} ({con['attr']} {con['op']} {v:g})"
    return limits, sources


def system_prompt(limits, sources):
    """The system message with each setting's real range, and the requirement behind it, filled in."""
    lines = []
    for k, (lo, hi) in limits.items():
        req = f" Limit set by requirement {sources[k]}." if k in sources else ""
        lines.append(f"- {k} ({lo:g} to {hi:g}): {SETTING_HELP[k]}" + req)
    return SYSTEM.replace("{ranges}", "\n".join(lines))


def parse_json(text):
    """
    Pull the {...} block out of a reply and parse it. Returns None if it isn't valid JSON.
    Models often wrap JSON in extra words ("Sure! Here's my proposal: {...}"), so we search for
    the part from the first "{" to the last "}" (re.S lets the match span several lines).
    """
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group())
    except json.JSONDecodeError:
        return None


def clamp_settings(proposed, current, limits=BOUNDS):
    """
    Turn the model's proposed settings into safe ones. For each setting in `limits` (the
    requirement limits when called from tune()):
      - not proposed       -> keep the current value (from the previous trial)
      - not a number       -> ignore it and keep the current value
      - outside its range  -> move it to the nearest allowed value (e.g. 5.0% slope becomes 1.5%)
    Anything not in `limits` (like "top_n": 100) is simply never read.
    Returns (safe settings, notes describing every correction, printed for the person watching).
    """
    out, notes = dict(current), []
    for k, (lo, hi) in limits.items():
        if k not in proposed:
            continue
        try:
            v = float(proposed[k])
        except (TypeError, ValueError):
            notes.append(f"{k}: ignored non-numeric value {proposed[k]!r}")
            continue
        if not lo <= v <= hi:
            notes.append(f"{k}: {v:g} is outside {lo:g}-{hi:g}, clamped")
            v = min(max(v, lo), hi)     # below the range -> lo, above it -> hi
        out[k] = v
    return out, notes


def summarize_trial(i, stats, sites):
    """
    One line of plain facts about a trial, for the model to read: its settings, the summary
    numbers, and the top few sites. This is ALL the model learns about each trial, so what's
    included here decides what it can reason about.
    """
    s = {k: stats["settings"][k] for k in BOUNDS}
    keys = ["n_sites", "skipped_for_blocked_approach", "best_mean_slope_pct", "worst_mean_slope_pct",
            "worst_end_to_end_grade_pct", "median_nearest_turbine_m"]
    res = {k: stats[k] for k in keys if k in stats}      # some keys are missing when a trial finds no sites
    top = [{"rank": x["rank"], "mean_slope_pct": x["mean_slope_pct"],
            "end_to_end_grade_pct": x["end_to_end_grade_pct"], "nearest_turbine_m": x["nearest_turbine_m"]}
           for x in sites[:SITES_SHOWN]]
    return f"Trial {i}: settings={json.dumps(s)} results={json.dumps(res)} top_sites={json.dumps(top)}"


# ============================================================================= THE AGENT LOOP
def tune(prep, goal=DEFAULT_GOAL, rounds=DEFAULT_ROUNDS, chat=llm.chat, limits=None, sources=None):
    """
    Run the agent: a baseline trial, then `rounds` rounds of propose -> check -> run, then a final pick.
    prep is the loaded data from windrunner_strip_finder.prepare(), loaded once and reused by every trial.

    `chat` is passed in rather than called directly, so the tests can hand in a fake model that
    needs no network or API key.
    `limits` / `sources` are the allowed ranges and the requirements behind them; by default they
    come from the system model (requirement_limits()).
    Returns (list of every trial, the final pick as {"best_trial": ..., "why": ...}).
    """
    if limits is None:
        limits, sources = requirement_limits()
    sources = sources or {}
    trials = []
    # The baseline uses the screen's defaults, moved inside the limits if a requirement has changed.
    defaults = {k: w.DEFAULT_SETTINGS[k] for k in limits}
    baseline, moved = clamp_settings(defaults, defaults, limits)
    note = " (moved inside the requirement limits)" if moved else ""
    run_trial(prep, trials, baseline, "baseline: default settings" + note)
    # The conversation so far. The model has no memory between calls, so the whole list is sent
    # every round; it grows by a question and an answer each time.
    messages = [{"role": "system", "content": system_prompt(limits, sources)}]
    for _ in range(rounds):
        # 1. Show the model the goal and every trial so far, and ask for the next settings.
        ask = f"Goal: {goal}\n\nTrials so far:\n{trial_history(trials)}\n\nPropose the next trial."
        messages.append({"role": "user", "content": ask})
        reply = chat(messages, temperature=EXPLORE_TEMPERATURE)
        messages.append({"role": "assistant", "content": reply})
        # 2-4. The guardrails. If the proposal fails one, tell the model why and move on.
        settings, reasoning, complaint = check_proposal(reply, trials, limits)
        if complaint:
            messages.append({"role": "user", "content": complaint})
            continue
        # 5. Act: run the real analysis with the checked settings.
        run_trial(prep, trials, settings, reasoning)
    return trials, final_pick(messages, trials, goal, chat)


def run_trial(prep, trials, settings, reasoning):
    """Run the REAL analysis with these settings and add everything about the result to `trials`."""
    sites, stats, fits = w.run(prep, settings)
    trials.append({"trial": len(trials), "reasoning": reasoning, "settings": stats["settings"],
                   "stats": stats, "sites": sites})
    print(summarize_trial(len(trials) - 1, stats, sites))


def trial_history(trials):
    """Every trial so far, one summary line each: what the model reads before each decision."""
    return "\n".join(summarize_trial(t["trial"], t["stats"], t["sites"]) for t in trials)


def check_proposal(reply, trials, limits):
    """
    The guardrails on one proposal. Returns (settings, reasoning, complaint): when complaint isn't
    None, the round is used up and the complaint is what the model is told.
    """
    # Format: the reply must be JSON with a "settings" part. A round lost this way is not retried,
    # so a model that keeps failing simply runs fewer trials.
    data = parse_json(reply)
    if not data or "settings" not in data:
        print("Agent reply was not valid JSON; asking again next round.")
        return None, None, "That was not valid JSON in the required shape. Try again."
    # Ranges: force the proposed settings into the ranges the requirements allow.
    current = {k: trials[-1]["settings"][k] for k in BOUNDS}
    settings, notes = clamp_settings(data["settings"], current, limits)
    if notes:
        print("Guardrails:", "; ".join(notes))
    # Repeats: reject a repeat of any earlier trial (it would waste a round on known results).
    is_repeat = any(all(t["settings"][k] == settings[k] for k in BOUNDS) for t in trials)
    if is_repeat:
        print("Agent repeated an earlier trial; skipped.")
        return None, None, "Those exact settings were already tried. Change something."
    return settings, str(data.get("reasoning", "")), None


def final_pick(messages, trials, goal, chat):
    """Show the model every trial, ask which one best meets the goal, and check its answer."""
    messages.append({"role": "user", "content": (
        f"Goal: {goal}\n\nAll trials:\n{trial_history(trials)}\n\nPick the single best trial for the goal. "
        'Reply with ONLY JSON: {"best_trial": <number>, "why": "<2-4 sentences citing the trial results>"}')})
    final = parse_json(chat(messages, temperature=PICK_TEMPERATURE)) or {}
    best = final.get("best_trial")
    # Guardrail: the pick must be a whole number naming a real trial. Otherwise fall back to a simple
    # rule (the trial with the most sites) rather than trusting a made-up answer.
    is_real_trial = isinstance(best, int) and 0 <= best < len(trials)
    if not is_real_trial:
        print("Agent's final pick was invalid; falling back to the trial with the most sites.")
        best = max(range(len(trials)), key=lambda i: trials[i]["stats"]["n_sites"])
        final = {"best_trial": best, "why": "Fallback: harness picked the trial with the most sites."}
    return final


def main():
    """Load the data once, run the agent, then save the full log, a summary, and the best trial's map."""
    # Command-line options: --goal "..." and --rounds N (defaults: DEFAULT_GOAL and DEFAULT_ROUNDS).
    ap = argparse.ArgumentParser()
    ap.add_argument("--goal", default=DEFAULT_GOAL)
    ap.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS)
    args = ap.parse_args()

    prep = w.prepare()                   # the slow part, once; every trial reuses it
    model = dt.load_model()              # the system model: source of the limits and of the final check
    limits, sources = requirement_limits(model=model)
    print_limits(limits, sources)
    trials, final = tune(prep, args.goal, args.rounds, limits=limits, sources=sources)
    best = trials[final["best_trial"]]
    # The harness's last check: does the picked trial meet every modeled requirement? The digital
    # thread does the checking, so the agent is held to exactly the rules the thread verifies.
    check = dt.check_run(model, best["settings"], best["sites"])

    write_trace(args.goal, limits, sources, final, check, trials)
    write_summary(args.goal, limits, sources, trials, final, check, model)
    save_best_map(prep, best)
    print("Saved agent_trace.json, agent_summary.md, agent_best_sites.png, agent_best_sites.csv")


def print_limits(limits, sources):
    """One line for the person watching: each setting's allowed range and the requirement behind it."""
    parts = []
    for k, (lo, hi) in limits.items():
        req = f" ({sources[k].split()[0]})" if k in sources else ""
        parts.append(f"{k} {lo:g}-{hi:g}" + req)
    print("Allowed ranges:", ", ".join(parts))


def write_trace(goal, limits, sources, final, check, trials):
    """
    The full audit log: the goal, the model, the limits, every trial's settings, reasoning, stats
    and sites, and the requirements check. default=float converts numpy numbers, which json can't
    write on its own.
    """
    check_rows = {rid: {"status": s, "detail": d} for rid, (s, d) in check.items()}
    with open("agent_trace.json", "w") as f:
        json.dump({"goal": goal, "model": llm.DEFAULT_MODEL, "limits": limits, "limit_sources": sources,
                   "final": final, "requirements_check": check_rows, "trials": trials},
                  f, indent=2, default=float)


def write_summary(goal, limits, sources, trials, final, check, model):
    """
    A readable summary: the allowed ranges, one table row per trial, the agent's pick and its
    reason, then the requirements check of the pick.
    """
    lines = [f"# Agent tuning summary\n\n**Goal:** {goal}\n\n**Model:** {llm.DEFAULT_MODEL}\n"]
    lines += ranges_table(limits, sources)
    lines += trials_table(trials)
    lines.append(f'\n**Agent\'s pick:** trial {final["best_trial"]}. {final.get("why", "")}\n')
    lines += check_table(check, model)
    lines.append("")
    with open("agent_summary.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def ranges_table(limits, sources):
    lines = [f"**Allowed ranges** (narrowed by the requirements in `{dt.MODEL_FILE}`):\n",
             "| Setting | Allowed range | Set by |", "|---|---|---|"]
    return lines + [f"| {k} | {lo:g} to {hi:g} | {sources.get(k, 'no requirement; screen limit')} |"
                    for k, (lo, hi) in limits.items()]


def trials_table(trials):
    lines = ["",
             "| Trial | Slope limit % | Separation m | Max dist m | Clearance m | Sites | Worst slope % "
             "| Agent's reasoning |",
             "|---|---|---|---|---|---|---|---|"]
    for t in trials:
        s, st = t["settings"], t["stats"]
        lines.append(f'| {t["trial"]} | {s["max_slope_pct"]} | {s["min_separation_m"]:.0f} | '
                     f'{s["max_dist_to_turbine_m"]:.0f} | {s["min_turbine_clearance_m"]:.0f} | '
                     f'{st["n_sites"]} | {st.get("worst_mean_slope_pct", "-")} | {t["reasoning"]} |')
    return lines


def check_table(check, model):
    failed = [rid for rid, (status, _) in check.items() if status == "FAIL"]
    verdict = f"**fails {', '.join(failed)}.**" if failed else "no modeled requirement fails."
    lines = [f"**Requirements check of the pick** (by the digital thread, against `{dt.MODEL_FILE}`): "
             + verdict + "\n",
             "| Requirement | Rule | Result | Detail |", "|---|---|---|---|"]
    for rid, (status, detail) in check.items():
        lines.append(f"| {rid} | `{model[rid]['expr']}` | {status} | {detail} |")
    return lines


def save_best_map(prep, best):
    """
    Save the chosen trial's map and table. The trial records don't keep the large "fits" grid
    (the light orange on the map), so the analysis is run once more with the best settings to get it.
    Note: this does not write run_settings.json, so site_report.py still describes step 1's run.
    """
    fits = w.run(prep, best["settings"])[2]
    w.save_outputs(prep["dem"], fits, best["sites"], prep["xs"], prep["ys"],
                   prep["turbines"], png="agent_best_sites.png", csv="agent_best_sites.csv")


if __name__ == "__main__":
    main()
