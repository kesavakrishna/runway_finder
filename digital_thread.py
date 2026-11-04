"""
A small digital thread: requirements -> system model -> GIS screen -> verification -> tests -> traceability.

  requirements.json            stands in for the requirements tool (e.g. Jama)
  windrunner_ground_ops.sysml  a simplified SysML v2-style model of the airstrip system (e.g. Genesys)
  windrunner_strip_finder.py   the GIS screen (the "analysis/simulation" tool)

What it does:
  1. Requirements quality: rule-based checks inspired by INCOSE writing guidance ("shall", vague words,
     compound requirements, missing measurable criteria). Optional LLM pass suggests rewrites.
  2. Model validation: reads the model's requirement constraints and checks that each threshold matches
     the number in the requirement text, and that the land-cover classes match what the screen uses.
  3. Digital thread: builds the GIS screen's settings FROM the model (strip length, slope, turbine
     distances), runs the screen, and records which requirement set each setting.
     Change a number in the model, rerun, and the screen follows.
  4. Verification: checks every modeled requirement against every site the screen found.
  5. Test cases: rule-based tests for every modeled requirement; optional LLM-drafted tests (including
     manual tests for unmodeled requirements). The harness rejects LLM tests that cite requirement IDs
     that don't exist or that leave out the requirement's threshold.
  6. Traceability matrix: requirement -> model element -> setting -> check -> result -> tests, with gaps flagged.

Outputs: thread_report.md, traceability.csv, test_cases.json, thread_sites.png, thread_sites.csv

Run:
  python digital_thread.py            # uses the LLM if NVIDIA_API_KEY is set
  python digital_thread.py --no-llm   # rules only
"""

import argparse
import json
import operator
import os
import re

import windrunner_strip_finder as w

REQ_FILE = "requirements.json"
MODEL_FILE = "windrunner_ground_ops.sysml"

# ============================================================================ 1. requirements quality
VAGUE_TERMS = ["adequate", "appropriate", "reasonable", "reasonably", "suitable", "sufficient", "as needed",
               "as required", "user-friendly", "easy", "fast", "quickly", "efficient", "robust", "flexible",
               "approximately", "minimize", "maximize", "if possible", "where possible", "etc", "and/or",
               "normal", "acceptable", "close to"]
WEAK_WORDS = ["should", "may", "might", "will", "could", "must"]   # INCOSE style: obligations use "shall"


def check_quality(req):
    """Return a list of plain-English problems with one requirement's wording."""
    text = req["text"].lower()
    issues = []
    n_shall = len(re.findall(r"\bshall\b", text))
    if n_shall == 0:
        issues.append("no 'shall', so it reads as a wish rather than an obligation")
    elif n_shall > 1:
        issues.append("more than one 'shall'; split it into separate requirements")
    weak = [wd for wd in WEAK_WORDS if re.search(rf"\b{wd}\b", text)]
    if weak:
        issues.append(f"weak word(s): {', '.join(weak)}")
    vague = [v for v in VAGUE_TERMS if re.search(rf"\b{re.escape(v)}\b", text)]
    if vague:
        issues.append(f"vague term(s) that can't be measured: {', '.join(vague)}")
    if re.search(r"\band (have|has|be|provide|support|allow|include)\b", text):
        issues.append("looks like two requirements joined by 'and'")
    if req.get("type") in ("performance", "safety") and not re.search(r"\d", text):
        issues.append("no number or measurable criterion, so it can't be verified")
    if re.search(r"\btb[dr]\b", text):
        issues.append("contains TBD/TBR")
    return issues


# ============================================================================ 2. parse the model
def _block(text, open_brace_idx):
    """Text inside the braces that open at open_brace_idx (handles nested braces)."""
    depth = 0
    for i in range(open_brace_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1:i]
    raise ValueError("unbalanced braces in model")


def parse_model(text):
    """Requirement definitions, their constraints, and what satisfies them, keyed by requirement ID."""
    defs = {}
    for m in re.finditer(r"requirement def <'([^']+)'>\s+(\w+)\s*\{", text):
        body = _block(text, m.end() - 1)
        doc = re.search(r"doc /\*(.*?)\*/", body, re.S)
        c = re.search(r"require constraint\s*\{\s*(.*?)\s*\}", body, re.S)
        expr, con = (c.group(1).strip() if c else None), None
        if expr:
            mm = re.fullmatch(r"([\w.]+)\s*(>=|<=|==|>|<)\s*(-?[\d.]+)", expr)
            if mm:
                con = {"attr": mm.group(1), "op": mm.group(2), "value": float(mm.group(3))}
            else:
                mm = re.fullmatch(r"([\w.]+)\s+in\s+\(([^)]*)\)", expr)
                if mm:
                    con = {"attr": mm.group(1), "op": "in",
                           "value": sorted(float(v) for v in mm.group(2).split(","))}
        defs[m.group(2)] = {"id": m.group(1), "def": m.group(2), "doc": doc.group(1).strip() if doc else "",
                            "expr": expr, "constraint": con}
    usages = dict(re.findall(r"requirement (\w+)\s*:\s*(\w+)\s*;", text))   # usage name -> def name
    satisfies = re.findall(r"satisfy (\w+) by ([\w.]+)\s*;", text)
    model = {}
    for d in defs.values():
        d["satisfied_by"] = [part for use, part in satisfies if usages.get(use) == d["def"]]
        model[d["id"]] = d
    return model


# ============================================================================ 3. model vs requirement text
def numbers_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def check_consistency(req, entry):
    """Problems where the model and the requirement text (or the screen code) disagree."""
    con = entry.get("constraint") if entry else None
    if not con:
        return []
    if con["op"] in (">=", "<=", ">", "<"):
        if not any(abs(con["value"] - n) < 1e-9 for n in numbers_in(req["text"])):
            return [f"model says {con['attr']} {con['op']} {con['value']:g}, but the requirement text says: "
                    f"\"{req['text']}\""]
    if con["op"] == "in" and con["attr"].endswith("landCoverClass"):
        if sorted(float(v) for v in w.SUITABLE_LANDCOVER) != con["value"]:
            return [f"model allows land-cover classes {con['value']}, but the screen code uses {w.SUITABLE_LANDCOVER}"]
    return []


# ============================================================================ 4. model -> screen settings
# How each model attribute connects to the GIS screen: which setting it drives and which result field checks it.
ATTRIBUTE_MAP = {
    "strip.lengthM": {"setting": "strip_length_m", "field": "strip_length_m"},
    "strip.maxPointGradePct": {"setting": "max_slope_pct", "field": None},
    "strip.endToEndGradePct": {"field": "end_to_end_grade_pct"},
    "approach.turbinePenetrations": {"field": "part77_penetrations"},
    "site.distanceToNearestTurbineM": {">=": "min_turbine_clearance_m", "<=": "max_dist_to_turbine_m",
                                       "field": "nearest_turbine_m"},
    "site.landCoverClass": {"field": None, "enforced_by": "the screen's land-cover filter"},
}


def derive_settings(model):
    """Screen settings built from the model's constraints, plus which requirement set each one."""
    settings, provenance = {}, {}
    for rid, entry in model.items():
        con = entry["constraint"]
        if not con or con["op"] == "in":
            continue
        info = ATTRIBUTE_MAP.get(con["attr"], {})
        key = info.get("setting") or info.get(con["op"])
        if key:
            settings[key] = con["value"]
            provenance[key] = rid
    return settings, provenance


# ============================================================================ 5. verification
OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt, "==": operator.eq}


def verify(model, sites, provenance, req_text=None, inconsistent=()):
    """For each modeled requirement: PASS / FAIL / enforced by the screen / not verifiable, with detail.
    Where the model and the text disagree, also reports how many sites would pass under the text's number."""
    results = {}
    enforced = set(provenance.values())
    req_text = req_text or {}
    for rid, entry in model.items():
        con = entry["constraint"]
        if not con:
            results[rid] = ("NOT VERIFIED", "model has no machine-readable constraint")
            continue
        info = ATTRIBUTE_MAP.get(con["attr"], {})
        field = info.get("field")
        if field and con["op"] in OPS:
            vals = [s[field] for s in sites if s.get(field) is not None]
            if not vals:
                results[rid] = ("NO DATA", "no sites (or no values) to check")
                continue
            ok = sum(OPS[con["op"]](v, con["value"]) for v in vals)
            status = "PASS" if ok == len(vals) else "FAIL"
            detail = f"{ok}/{len(vals)} sites meet {con['attr']} {con['op']} {con['value']:g}"
            text_nums = [n for n in numbers_in(req_text.get(rid, "")) if n != con["value"]]
            if rid in inconsistent and text_nums:
                alt = min(text_nums, key=lambda n: abs(n - con["value"]))   # the text's version of this threshold
                ok_alt = sum(OPS[con["op"]](v, alt) for v in vals)
                alt_s = f"{alt:.1f}" if alt == int(alt) and alt < 10 else f"{alt:g}"
                detail += f"; under the text's {alt_s} instead, {ok_alt}/{len(vals)} would pass"
            results[rid] = (status, detail)
        elif rid in enforced or info.get("enforced_by"):
            how = info.get("enforced_by") or f"screen setting derived from {rid}"
            results[rid] = ("PASS (by design)", f"enforced by {how}; every reported site satisfies it")
        else:
            results[rid] = ("NOT VERIFIED", f"no automated check for {con['attr']}")
    return results


# ============================================================================ 6. test cases
def template_tests(model):
    """One automated test per modeled requirement, generated directly from its constraint."""
    tests = []
    for rid, entry in sorted(model.items()):
        con = entry["constraint"]
        if not con:
            continue
        info = ATTRIBUTE_MAP.get(con["attr"], {})
        field = info.get("field")
        if field:
            procedure = f"Run the screen with model-derived settings; read '{field}' for every reported site."
            criteria = f"Every site has {field} {con['op']} {con['value']:g}."
        else:
            procedure = "Inspect the screen configuration used for the run."
            criteria = (f"Land-cover filter allows exactly classes {[int(v) for v in con['value']]}."
                        if con["op"] == "in" else
                        f"Screen setting '{info.get('setting')}' equals {con['value']:g} from the model.")
        tests.append({"test_id": f"TC-{rid}-01", "requirement_id": rid, "objective": entry["doc"] or entry["def"],
                      "procedure": procedure, "pass_criteria": criteria, "automated": True, "source": "template"})
    return tests


TEST_PROMPT = """You are a test engineer. Draft verification test cases for these airstrip-siting requirements.
For each requirement, write one test. If the requirement is vague, write the test you would need and say in
"notes" what must be clarified first. Use only the requirement IDs given. Put each requirement's numeric
threshold, if it has one, in pass_criteria.

Reply with ONLY JSON in this shape:
{"tests": [{"test_id": "LLM-REQ-001-01", "requirement_id": "REQ-001", "objective": "...", "procedure": "...",
"pass_criteria": "...", "automated": true, "notes": "..."}]}

Requirements:
"""


def llm_tests(reqs, model, chat):
    """LLM-drafted tests, checked by the harness. Returns (accepted, rejected)."""
    lines = []
    for r in reqs:
        con = model.get(r["id"], {}).get("expr")
        lines.append(f'- {r["id"]} ({r["name"]}): {r["text"]}' + (f"  [model constraint: {con}]" if con else ""))
    reply = chat([{"role": "user", "content": TEST_PROMPT + "\n".join(lines)}], temperature=0.2)
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        drafted = json.loads(m.group())["tests"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        drafted = []
    valid_ids = {r["id"] for r in reqs}
    text_by_id = {r["id"]: r["text"] for r in reqs}
    accepted, rejected = [], []
    for t in drafted:
        if not isinstance(t, dict):
            continue
        rid = t.get("requirement_id")
        missing = [k for k in ("test_id", "requirement_id", "procedure", "pass_criteria") if not t.get(k)]
        if missing:
            rejected.append({**t, "reason": f"missing {missing}"})
        elif rid not in valid_ids:
            rejected.append({**t, "reason": f"cites unknown requirement {rid}"})
        else:
            needed = numbers_in(text_by_id[rid])
            con = model.get(rid, {}).get("constraint")
            if con and con["op"] in (">=", "<=", ">", "<", "=="):   # "==" so e.g. "penetrations == 0" counts
                needed = needed + [con["value"]]
            have = numbers_in(str(t["pass_criteria"]))
            if needed and not any(abs(a - b) < 1e-9 for a in needed for b in have):
                rejected.append({**t, "reason": "pass criteria leave out the requirement's threshold"})
            else:
                accepted.append({**t, "source": "llm-draft (needs engineer review)"})
    return accepted, rejected


QUALITY_PROMPT = """You review engineering requirements. For each requirement below, which has wording problems,
suggest one rewritten version that is singular, uses "shall", and is measurable. Where a number is needed but
unknown, write [TBD: what must be decided] instead of inventing one. Reply with ONLY JSON:
{"suggestions": [{"id": "REQ-008", "suggested_text": "...", "note": "..."}]}

Requirements and the problems found:
"""


def llm_rewrites(reqs, quality, chat):
    flagged = [r for r in reqs if quality[r["id"]]]
    if not flagged:
        return []
    body = "\n".join(f'- {r["id"]}: {r["text"]}  Problems: {"; ".join(quality[r["id"]])}' for r in flagged)
    reply = chat([{"role": "user", "content": QUALITY_PROMPT + body}], temperature=0.2)
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        sugg = json.loads(m.group())["suggestions"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        return []
    ids = {r["id"] for r in flagged}
    return [s for s in sugg if isinstance(s, dict) and s.get("id") in ids and s.get("suggested_text")]


# ============================================================================ 7. traceability + report
def build_trace(reqs, model, quality, consistency, provenance, verification, tests):
    settings_by_req = {}
    for key, rid in provenance.items():
        settings_by_req.setdefault(rid, []).append(key)
    rows = []
    for r in reqs:
        rid, entry = r["id"], model.get(r["id"])
        status_v = verification.get(rid, ("NOT VERIFIED", "not in the model"))[0]
        flags = []
        if consistency[rid]:
            flags.append("INCONSISTENT")
        if status_v == "FAIL":
            flags.append("FAILING")
        if quality[rid]:
            flags.append("NEEDS REWRITE")
        if not entry:
            flags.append("GAP: not in model")
        elif status_v.startswith("NOT") or status_v == "NO DATA":
            flags.append("GAP: not verified")
        overall = "; ".join(flags) or "OK"
        rows.append({
            "requirement": rid, "name": r["name"],
            "quality_issues": len(quality[rid]),
            "model_element": entry["def"] if entry else "",
            "satisfied_by": ", ".join(entry["satisfied_by"]) if entry else "",
            "constraint": entry["expr"] if entry and entry["expr"] else "",
            "drives_setting": ", ".join(settings_by_req.get(rid, [])),
            "verification": status_v,
            "tests": sum(t["requirement_id"] == rid for t in tests),
            "status": overall,
        })
    return rows


def write_report(path, reqs, quality, rewrites, consistency, settings, provenance, stats, verification,
                 tests, rejected, rows):
    L = ["# WindRunner airstrip siting: digital thread report", "",
         "_Illustrative requirements and model written for this demo; not Radia data._", ""]
    n_ok = sum(row["status"] == "OK" for row in rows)
    L += ["## Summary", "", f"{len(reqs)} requirements: {n_ok} OK, {len(reqs) - n_ok} need attention (section 7). "
          f"The screen, run with settings taken from the model, found {stats['n_sites']} site(s).", ""]

    L += ["## 1. Requirements quality", "", "| Req | Problems found |", "|---|---|"]
    for r in reqs:
        L.append(f"| {r['id']} | {'; '.join(quality[r['id']]) or 'none'} |")
    if rewrites:
        L += ["", "**Suggested rewrites (LLM; an engineer must approve before changing the requirement):**", ""]
        L += [f"- **{s['id']}**: {s['suggested_text']}" + (f" _({s['note']})_" if s.get("note") else "") for s in rewrites]

    L += ["", "## 2. Model validation (model vs. requirement text vs. code)", ""]
    probs = [(rid, p) for rid, ps in consistency.items() for p in ps]
    L += [f"- **{rid}**: {p}" for rid, p in probs] or ["No inconsistencies found."]

    L += ["", "## 3. Screen settings derived from the model", "", "| Setting | Value | Set by |", "|---|---|---|"]
    for k, v in settings.items():
        L.append(f"| {k} | {v:g} | {provenance[k]} |")

    L += ["", "## 4. Verification against the screen's results", "", "| Req | Result | Detail |", "|---|---|---|"]
    for rid, (st, det) in sorted(verification.items()):
        L.append(f"| {rid} | {st} | {det} |")

    L += ["", "## 5. Test cases", "", f"{len(tests)} accepted test case(s), saved in test_cases.json."]
    if rejected:
        L += ["", f"Rejected {len(rejected)} LLM-drafted test(s):"]
        L += [f"- {t.get('test_id', '?')} ({t.get('requirement_id', '?')}): {t['reason']}" for t in rejected]

    L += ["", "## 6. Traceability matrix", "",
          "| Req | Name | Model element | Satisfied by | Drives setting | Verification | Tests | Status |",
          "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        L.append(f"| {row['requirement']} | {row['name']} | {row['model_element'] or '-'} | {row['satisfied_by'] or '-'} "
                 f"| {row['drives_setting'] or '-'} | {row['verification']} | {row['tests']} | **{row['status']}** |")

    gaps = [row for row in rows if row["status"] != "OK"]
    L += ["", "## 7. What needs attention", ""]
    for g in gaps:
        rid, why = g["requirement"], []
        if "INCONSISTENT" in g["status"]:
            why.append("the model and the requirement text disagree; decide which is right, then fix the other")
        if "FAILING" in g["status"]:
            why.append(verification[rid][1])
        if "NEEDS REWRITE" in g["status"]:
            why.append("rewrite it so it is singular and measurable (section 1)")
        if "not in model" in g["status"]:
            why.append("add it to the system model with a constraint the screen or a test can check")
        elif "not verified" in g["status"]:
            why.append("add an automated check or a manual test")
        L.append(f"- **{rid} ({g['name']})**: {'; '.join(why)}.")
    if not gaps:
        L.append("Nothing: every requirement is modeled, verified, and tested.")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


# ============================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true", help="skip the LLM steps (rules only)")
    args = ap.parse_args()

    with open(REQ_FILE) as f:
        reqs = json.load(f)["requirements"]
    with open(MODEL_FILE) as f:
        model = parse_model(f.read())
    print(f"Loaded {len(reqs)} requirements and {len(model)} modeled requirements")

    quality = {r["id"]: check_quality(r) for r in reqs}
    consistency = {r["id"]: check_consistency(r, model.get(r["id"])) for r in reqs}

    settings, provenance = derive_settings(model)
    print("Screen settings from the model:", settings)
    prep = w.prepare()
    sites, stats, fits = w.run(prep, settings)
    w.save_outputs(prep["dem"], fits, sites, prep["xs"], prep["ys"], prep["turbines"],
                   png="thread_sites.png", csv="thread_sites.csv")
    verification = verify(model, sites, provenance, req_text={r["id"]: r["text"] for r in reqs},
                          inconsistent={rid for rid, p in consistency.items() if p})

    tests, rejected, rewrites = template_tests(model), [], []
    use_llm = False
    if not args.no_llm:
        import llm   # importing llm loads NVIDIA_API_KEY from .env, so check for the key after this
        use_llm = bool(os.environ.get("NVIDIA_API_KEY"))
    if use_llm:
        drafted, rejected = llm_tests(reqs, model, llm.chat)
        tests += drafted
        rewrites = llm_rewrites(reqs, quality, llm.chat)
        print(f"LLM: {len(drafted)} test(s) accepted, {len(rejected)} rejected, {len(rewrites)} rewrite suggestion(s)")
    else:
        print("Skipping LLM steps (use NVIDIA_API_KEY and drop --no-llm to enable them)")

    rows = build_trace(reqs, model, quality, consistency, provenance, verification, tests)
    with open("test_cases.json", "w") as f:
        json.dump({"tests": tests, "rejected": rejected}, f, indent=2)
    import pandas as pd
    pd.DataFrame(rows).to_csv("traceability.csv", index=False)
    write_report("thread_report.md", reqs, quality, rewrites, consistency, settings, provenance, stats,
                 verification, tests, rejected, rows)
    print("Saved thread_report.md, traceability.csv, test_cases.json, thread_sites.png, thread_sites.csv")


if __name__ == "__main__":
    main()
