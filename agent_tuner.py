"""
Step 6: a small agent harness that tunes the airstrip screen toward a goal written in plain English.

How it works (one "trial" per round):
  1. The harness runs the real analysis once with default settings (trial 0).
  2. The LLM sees the goal, the allowed range for each setting, and the results of every trial so far.
  3. It replies with JSON: its reasoning plus the settings to try next.
  4. The harness checks the reply, clamps each setting into its allowed range, runs the analysis
     (the code computes every number), and adds the results to the history.
  5. After the last round, the LLM picks the best trial and explains why. The harness confirms the
     pick is a real trial, then saves that trial's map and table.

Division of labor: the LLM decides what to try and explains the trade-offs; the code does all the
math. Every trial is logged to agent_trace.json so a person can audit what the agent did.

Run:
  python agent_tuner.py
  python agent_tuner.py --rounds 8 --goal "Find at least 8 sites, all within 5 km of a turbine."
"""

import argparse
import json
import re

import llm
import windrunner_strip_finder as w

DEFAULT_GOAL = ("Find at least 6 distinct candidate sites. Every site should have an average slope under "
                "1.0% and an end-to-end grade under 1.0%. Prefer sites closer to the turbines. "
                "Never accept a slope limit above 2.0%.")

# Guardrails: the agent can only move settings inside these ranges, whatever it asks for.
BOUNDS = {
    "max_slope_pct": (0.8, 2.0),
    "min_separation_m": (2000, 10000),
    "max_dist_to_turbine_m": (3000, 20000),
    "min_turbine_clearance_m": (500, 3000),
}

SYSTEM = """You are tuning a GIS screening tool that finds places for a 1,830 m airstrip near wind farms.
You choose settings; the harness runs the real analysis and reports the results. You never compute
results yourself.

Settings you can change, with their allowed ranges:
- max_slope_pct (0.8 to 2.0): per-pixel slope limit. Higher finds more sites but rougher ground.
- min_separation_m (2000 to 10000): minimum distance between reported sites. Lower allows more, closer sites.
- max_dist_to_turbine_m (3000 to 20000): how far from the wind farm a site may be.
- min_turbine_clearance_m (500 to 3000): how close to a turbine a site may be.

Change one or two settings per trial so you can tell what caused each effect.
Reply with ONLY a JSON object, no other text, in this exact shape:
{"reasoning": "<one or two sentences>", "settings": {"max_slope_pct": 1.5, "min_separation_m": 5000,
 "max_dist_to_turbine_m": 10000, "min_turbine_clearance_m": 1000}}
"""


def parse_json(text):
    """Pull the first {...} block out of a reply and parse it. Returns None if it isn't valid JSON."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group())
    except json.JSONDecodeError:
        return None


def clamp_settings(proposed, current):
    """Keep only known keys, coerce to numbers, and force each into its allowed range."""
    out, notes = dict(current), []
    for k, (lo, hi) in BOUNDS.items():
        if k not in proposed:
            continue
        try:
            v = float(proposed[k])
        except (TypeError, ValueError):
            notes.append(f"{k}: ignored non-numeric value {proposed[k]!r}")
            continue
        if not lo <= v <= hi:
            notes.append(f"{k}: {v} is outside {lo}-{hi}, clamped")
            v = min(max(v, lo), hi)
        out[k] = v
    return out, notes


def summarize_trial(i, stats, sites):
    """Compact, factual description of one trial for the agent to read."""
    s = {k: stats["settings"][k] for k in BOUNDS}
    keys = ["n_sites", "skipped_for_blocked_approach", "best_mean_slope_pct", "worst_mean_slope_pct",
            "worst_end_to_end_grade_pct", "median_nearest_turbine_m"]
    res = {k: stats[k] for k in keys if k in stats}
    top = [{"rank": x["rank"], "mean_slope_pct": x["mean_slope_pct"],
            "end_to_end_grade_pct": x["end_to_end_grade_pct"], "nearest_turbine_m": x["nearest_turbine_m"]}
           for x in sites[:3]]
    return f"Trial {i}: settings={json.dumps(s)} results={json.dumps(res)} top_sites={json.dumps(top)}"


def tune(prep, goal=DEFAULT_GOAL, rounds=6, chat=llm.chat):
    trials = []

    def do_trial(settings, reasoning):
        sites, stats, fits = w.run(prep, settings)
        trials.append({"trial": len(trials), "reasoning": reasoning, "settings": stats["settings"],
                       "stats": stats, "sites": sites})
        print(summarize_trial(len(trials) - 1, stats, sites))

    do_trial({}, "baseline: default settings")
    messages = [{"role": "system", "content": SYSTEM}]
    for _ in range(rounds):
        history = "\n".join(summarize_trial(t["trial"], t["stats"], t["sites"]) for t in trials)
        messages.append({"role": "user", "content": f"Goal: {goal}\n\nTrials so far:\n{history}\n\nPropose the next trial."})
        reply = chat(messages, temperature=0.4)
        messages.append({"role": "assistant", "content": reply})
        data = parse_json(reply)
        if not data or "settings" not in data:
            messages.append({"role": "user", "content": "That was not valid JSON in the required shape. Try again."})
            print("Agent reply was not valid JSON; asking again next round.")
            continue
        current = {k: trials[-1]["settings"][k] for k in BOUNDS}
        settings, notes = clamp_settings(data["settings"], current)
        if notes:
            print("Guardrails:", "; ".join(notes))
        if any(all(t["settings"][k] == settings[k] for k in BOUNDS) for t in trials):
            messages.append({"role": "user", "content": "Those exact settings were already tried. Change something."})
            print("Agent repeated an earlier trial; skipped.")
            continue
        do_trial(settings, str(data.get("reasoning", "")))

    # final pick
    history = "\n".join(summarize_trial(t["trial"], t["stats"], t["sites"]) for t in trials)
    messages.append({"role": "user", "content": (
        f"Goal: {goal}\n\nAll trials:\n{history}\n\nPick the single best trial for the goal. Reply with ONLY "
        'JSON: {"best_trial": <number>, "why": "<2-4 sentences citing the trial results>"}')})
    final = parse_json(chat(messages, temperature=0.1)) or {}
    best = final.get("best_trial")
    if not isinstance(best, int) or not 0 <= best < len(trials):
        print("Agent's final pick was invalid; falling back to the trial with the most sites.")
        best = max(range(len(trials)), key=lambda i: trials[i]["stats"]["n_sites"])
        final = {"best_trial": best, "why": "Fallback: harness picked the trial with the most sites."}
    return trials, final


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--goal", default=DEFAULT_GOAL)
    ap.add_argument("--rounds", type=int, default=6)
    args = ap.parse_args()

    prep = w.prepare()
    trials, final = tune(prep, args.goal, args.rounds)
    best = trials[final["best_trial"]]

    with open("agent_trace.json", "w") as f:
        json.dump({"goal": args.goal, "model": llm.DEFAULT_MODEL, "final": final, "trials": trials},
                  f, indent=2, default=float)
    lines = [f"# Agent tuning summary\n\n**Goal:** {args.goal}\n\n**Model:** {llm.DEFAULT_MODEL}\n",
             "| Trial | Slope limit % | Separation m | Max dist m | Clearance m | Sites | Worst slope % | Agent's reasoning |",
             "|---|---|---|---|---|---|---|---|"]
    for t in trials:
        s, st = t["settings"], t["stats"]
        lines.append(f'| {t["trial"]} | {s["max_slope_pct"]} | {s["min_separation_m"]:.0f} | '
                     f'{s["max_dist_to_turbine_m"]:.0f} | {s["min_turbine_clearance_m"]:.0f} | {st["n_sites"]} | '
                     f'{st.get("worst_mean_slope_pct", "-")} | {t["reasoning"]} |')
    lines.append(f'\n**Agent\'s pick:** trial {final["best_trial"]}. {final.get("why", "")}\n')
    with open("agent_summary.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # save the chosen trial's map and table, and its settings so site_report.py can describe it
    w.save_outputs(prep["dem"], w.run(prep, best["settings"])[2], best["sites"], prep["xs"], prep["ys"],
                   prep["turbines"], png="agent_best_sites.png", csv="agent_best_sites.csv")
    print("Saved agent_trace.json, agent_summary.md, agent_best_sites.png, agent_best_sites.csv")


if __name__ == "__main__":
    main()
