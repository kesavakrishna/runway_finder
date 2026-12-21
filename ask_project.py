"""
Ask the project: an LLM agent that answers questions about the project by calling tools.
(Needs the outputs of run_all.py, and NVIDIA_API_KEY like the other LLM steps.)

HOW IT WORKS
  The model sees the question and a list of tools. Each turn it replies with JSON, either
    {"tool": "sites", "args": {"rank": 3}}            the harness runs the tool and sends back its result
    {"answer": "...", "sources": ["sites"]}           the final answer
  The tools read the data layer (project_data.py) or run the real screen, so the code computes every
  fact; the model only decides which tools to call and puts the results into words.

THE HARNESS
  - An unknown tool or bad arguments get an error message back, never a run.
  - At most MAX_STEPS tool calls, so it always ends.
  - Every number in the answer must appear in a tool result (site_report.py's number check), and
    ranges, "most/least" and "higher/lower" claims are checked against the sites (its comparison check).
  - Each answer lists the sources it used and when each was last updated, so a stale answer shows.

Run:
  python ask_project.py "Which rough sites are within 2 km of a turbine?"
"""

import json
import sys

import llm
import place
import project_data as pdata
import site_report as sr
from agent_tuner import parse_json

MAX_STEPS = 6                # tool calls per question, so a confused model can't loop forever
TOOL_TEMPERATURE = 0.1       # low: picking tools and quoting results needs care, not creativity
SITE_COLUMNS = ["rank", "approx_runway", "mean_slope_pct", "end_to_end_grade_pct", "elevation_m",
                "nearest_turbine_m", "part77_penetrations", "wind_coverage_pct", "ground_p95_slope_pct",
                "ground_check", "soil_main", "soil_wet_pct", "soil_unsurveyed_pct", "soil_check",
                "soil_strength", "soil_aashto", "soil_subgrade", "roads_crossing", "road_check", "land_check", "land_managers", "airspace_check",
                "airspace_notes", "flood_check", "wetlands", "lat", "lon"]


# ============================================================================= THE TOOLS
# Each tool returns plain data (dicts and lists) and never raises: problems come back as {"error": ...},
# which the harness passes to the model so it can fix its call.
def tool_sources():
    return {"sources": pdata.catalog()}


def tool_sites(rank=None):
    df = pdata.load("sites")
    df = df[[c for c in SITE_COLUMNS if c in df.columns]]
    if rank is not None:
        df = df[df["rank"] == int(rank)]
        if df.empty:
            return {"error": f"no site with rank {rank}; ranks go from 1 to {len(pdata.load('sites'))}"}
        return {"sites": df.to_dict("records")}
    return {"sites": df.to_dict("records"), "counted_by_the_code": sr.check_facts(df)}


def tool_requirements():
    texts = {r["id"]: r["text"] for r in pdata.load("requirements")["requirements"]}
    rows = pdata.load("traceability")[["requirement", "name", "constraint", "verification", "status"]]
    rows = rows.fillna("")
    return {"requirements": [{**r, "text": texts.get(r["requirement"], "")} for r in rows.to_dict("records")]}


def tool_site_requirements(rank):
    """Every modeled requirement checked against one site (the digital thread's own verify())."""
    import digital_thread as dt
    found = tool_sites(rank)
    if "error" in found:
        return found
    df = pdata.load("sites")                          # the full row: verify() needs every column
    site = df[df["rank"] == int(rank)].iloc[0].to_dict()
    model = dt.parse_model(pdata.load("model"))
    _, provenance = dt.derive_settings(model)
    checks = dt.verify(model, [site], provenance)
    by_requirement = {rid: {"status": s, "detail": d} for rid, (s, d) in checks.items()}
    return {"rank": site["rank"], "checks": by_requirement}


def tool_validation():
    """The headline numbers of validate.py: real runways accepted, and picks as flat as a real runway."""
    from ground_check import RUNWAY_YARDSTICK, as_flat_as_runways
    out = {"nearby": runway_counts("validation_runways")}
    if place.CENTER:                          # the rest of the validation is about Limon
        return out
    runways = pdata.load("validation_runways")
    runways = runways[runways["tested"]]
    picks = pdata.load("validation_picks").dropna(subset=["flatness.median_slope_pct"])
    out["runways_tested"] = len(runways)
    for option in ("before", "after"):
        rows = picks[picks["option"] == option]
        flat = sum(as_flat_as_runways({"median_slope_pct": r["flatness.median_slope_pct"],
                                       "p95_slope_pct": r["flatness.p95_slope_pct"]}, RUNWAY_YARDSTICK)
                   for _, r in rows.iterrows())
        out[option] = {"runways_accepted_terrain_only": int(runways[f"options.{option}.terrain_ok"].sum()),
                       "runways_accepted_all_rules": int(runways[f"options.{option}.found"].sum()),
                       "sites_picked": len(rows), "picks_as_flat_as_a_real_runway": int(flat)}
    out["held_out"] = held_out_counts()
    return out


def runway_counts(source):
    """
    Check 1 in four numbers. Many real runways are steeper than the aircraft's limit, and rejecting those is
    right, so the fair score counts only the runways that meet the limit on bare-earth data.
    """
    import windrunner_strip_finder as w
    runways = pdata.load(source)
    runways = runways[runways["tested"]]
    accepted = runways["options.after.terrain_ok"].astype(bool)
    meets = runways["flatness.p95_slope_pct"] <= w.MAX_SLOPE_PCT
    return {"real_runways_tested": len(runways), "accepted": int(accepted.sum()),
            "meet_the_slope_rule_on_bare_earth": int(meets.sum()),
            "accepted_of_those_that_meet_it": int((accepted & meets).sum())}


def held_out_counts():
    """Real runways accepted on the held-out set, which the flatness fix was never tuned on."""
    try:
        held = pdata.load("validation_heldout")
    except FileNotFoundError:
        return "not run yet"
    held = held[held["tested"]]
    accepted = {f"{o}_accepted_terrain_only": int(held[f"options.{o}.terrain_ok"].sum())
                for o in ("before", "after")}
    return {"runways_tested": len(held), **accepted}


def tool_changes(last=10):
    """The most recent decisions that changed the project's behavior, newest first."""
    return {"changes": list(reversed(pdata.load("change_log")))[:int(last)]}


_PREP = {}       # each place's loaded maps, kept after the first what-if (loading takes a few seconds)


def tool_what_if(settings):
    """Run the REAL screen with changed settings, and check the result against the requirements."""
    import digital_thread as dt
    import windrunner_strip_finder as w
    allowed = f"settings must be numbers for these keys only: {', '.join(w.DEFAULT_SETTINGS)}"
    if not isinstance(settings, dict):
        return {"error": allowed}
    unknown = [k for k in settings if k not in w.DEFAULT_SETTINGS]
    not_numbers = [k for k, v in settings.items() if not isinstance(v, (int, float)) or isinstance(v, bool)]
    if unknown or not_numbers:
        return {"error": allowed}
    if place.NAME not in _PREP:
        _PREP[place.NAME] = w.prepare()
    sites, stats, _ = w.run(_PREP[place.NAME], settings)
    model = dt.parse_model(pdata.load("model"))
    fails = [rid for rid, (s, _) in dt.check_run(model, stats["settings"], sites).items() if s == "FAIL"]
    top = [{k: s[k] for k in ("rank", "mean_slope_pct", "end_to_end_grade_pct", "nearest_turbine_m")}
           for s in sites[:5]]
    return {"settings_used": stats["settings"], "n_sites": len(sites), "top_sites": top,
            "requirements_failed": fails}


# name: (function, what it does, its arguments, the data sources it reads)
TOOLS = {
    "sources": (tool_sources, "every data source, with when it was last updated", "none", []),
    "sites": (tool_sites, "the screen's ranked sites (all, or one rank) with slopes, turbine distance and "
              "the bare-earth ground check (flat or rough), and the soil check: 'wet' means more than 5% of the "
              "strip floods or ponds (soil_wet_pct is how much), soil strength ('weak' means more than 5% is "
              "rated very limited for unpaved roads), the subgrade ('good' sand or gravel, 'fair' silt, 'poor' clay), and the road check: 'road crosses' means a road "
              "mapped on OpenStreetMap crosses the strip, and the land check: 'private', or who manages the public land "
              "under it, the airspace check ('clear', or near an airport or under airspace reaching the ground), "
              "FEMA's flood zone (flood_check) and any mapped wetlands", '{"rank": <optional int>}', ["sites"]),
    "requirements": (tool_requirements, "every requirement: its text, model rule, verification and status",
                     "none", ["requirements", "traceability"]),
    "site_requirements": (tool_site_requirements, "every modeled requirement checked against one site",
                          '{"rank": <int>}', ["sites", "model"]),
    "validation": (tool_validation, "how the screen did against the real runways near this place (for "
                   "Limon also a held-out set, and before and after the flatness fix)", "none",
                   ["validation_runways", "validation_heldout", "validation_picks"]),
    "changes": (tool_changes, "recent decisions that changed the project (lessons approved, rule changes, "
                "evals): when, by whom and why", '{"last": <optional int, default 10>}',
                ["change_log"]),
    "what_if": (tool_what_if, "run the real screen with changed settings (slow: a few seconds) and check "
                "the result against the requirements", '{"settings": {"max_slope_pct": 1.2, ...}}',
                ["model"]),
}

SYSTEM = """You answer questions about an airstrip-siting project by calling tools. You never compute
or estimate anything yourself: every fact in your answer must come from a tool result.

Tools:
{tools}

Each reply must be ONLY one JSON object, either a tool call:
{{"tool": "<name>", "args": {{...}}}}
or, once the tool results answer the question, the final answer:
{{"answer": "<2-5 plain sentences, citing site ranks and values from the tool results>"}}
A question about changed settings ("what if", "if the clearance were 500 m") needs the what_if tool: a
requirement can fail because a setting breaks it, even when today's sites look fine, and only what_if
checks that.
If the tools can't answer the question, say so in the answer instead of guessing."""


def system_prompt(tools):
    listed = "\n".join(f"- {name}: {about}. Args: {args}" for name, (_, about, args, _) in tools.items())
    return SYSTEM.format(tools=listed) + f"\nThe place being screened: the area around {place.NAME}."


# ============================================================================= THE LOOP
def run_tool(name, args, tools):
    """Run one tool call, turning every kind of failure into an error message for the model."""
    if name not in tools:
        return {"error": f"unknown tool {name!r}; use one of: {', '.join(tools)}"}
    if not isinstance(args, dict):
        return {"error": "args must be a JSON object"}
    try:
        return tools[name][0](**args)
    except (TypeError, ValueError, KeyError) as e:          # wrong or missing arguments
        return {"error": f"bad arguments for {name}: {e}"}
    except FileNotFoundError as e:                           # that step hasn't been run yet
        return {"error": str(e)}


def ask(question, chat=llm.chat, tools=TOOLS, max_steps=MAX_STEPS):
    """
    Answer one question. Returns {"answer", "calls" (every tool call and result), "sources" (with
    freshness), "unverified_numbers", "wrong_comparisons"}.
    """
    messages = [{"role": "system", "content": system_prompt(tools)}, {"role": "user", "content": question}]
    calls = []
    for _ in range(max_steps + 1):         # +1: the last turn is for the answer
        reply = model_turn(chat, messages)
        if reply is None:
            gave_up = ("The model stopped without answering (it can run out of thinking room on long "
                       "questions). Try again, or ask something narrower.")
            return checked_answer(gave_up, question, calls, tools)
        messages.append({"role": "assistant", "content": reply})
        data = parse_json(reply) or {}
        if "answer" in data:
            return checked_answer(str(data["answer"]), question, calls, tools)
        if "tool" not in data or len(calls) >= max_steps:
            note = "Reply with ONLY one JSON object: a tool call or the final answer."
            if len(calls) >= max_steps:
                note = "No more tool calls are allowed. Give the final answer now from the results you have."
            messages.append({"role": "user", "content": note})
            continue
        result = run_tool(data["tool"], data.get("args") or {}, tools)
        calls.append({"tool": data["tool"], "args": data.get("args") or {}, "result": result})
        shown = json.dumps(result, default=str)
        messages.append({"role": "user", "content": f"Result of {data['tool']}: {shown}"})
    return checked_answer("I couldn't answer within the step limit.", question, calls, tools)


def model_turn(chat, messages):
    """
    One reply from the model, or None if it can't give one. llm.chat() already retries when the model
    runs out of thinking room (and finally tries with thinking off); if it still fails it stops the
    program (SystemExit). In an interactive agent one failed turn shouldn't end everything, so it
    becomes a clear message instead.
    """
    try:
        return chat(messages, temperature=TOOL_TEMPERATURE)
    except SystemExit as e:
        print(f"Model turn failed: {e}")
        return None


def checked_answer(answer, question, calls, tools):
    """The answer plus the harness's checks: numbers against the tool results, and the sources used."""
    seen = " ".join(json.dumps(c["result"], default=str) for c in calls) + " " + question
    allowed = {float(n.replace(",", "")) for n in sr.NUM_RE.findall(seen)}
    allowed |= {n / 1000 for n in allowed}           # meters -> kilometers
    allowed.add(77)                                  # "Part 77" is the name of an FAA rule, not a value
    used = sorted({s for c in calls if c["tool"] in tools for s in tools[c["tool"]][3]})
    wrong = []
    if "sites" in used:
        wrong = sr.wrong_comparisons(answer, pdata.load("sites"))
    return {"answer": answer, "calls": calls, "sources": [pdata.source(s) for s in used],
            "unverified_numbers": sr.unverified_numbers(answer, allowed), "wrong_comparisons": wrong}


def main():
    question = " ".join(sys.argv[1:]) or "Which sites did the ground check flag as rough, and why?"
    result = ask(question)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # LLM text may hold characters Windows lacks
    print(f"\nQ: {question}\n\nA: {result['answer']}\n")
    for c in result["calls"]:
        print(f"  tool: {c['tool']} {json.dumps(c['args'])}")
    for s in result["sources"]:
        print(f"  source: {s['file']} (updated {s['updated']})")
    for n, ctx in result["unverified_numbers"]:
        print(f"  CHECK: {n} isn't in any tool result: ...{ctx}...")
    for part, why in result["wrong_comparisons"]:
        print(f"  CHECK: \"{part}\": {why}")


if __name__ == "__main__":
    main()
