"""
A small digital thread: requirements -> system model -> GIS screen -> verification -> tests -> traceability.
(Run order: step 5 in README.md.)

WHAT IS A DIGITAL THREAD?
  Normally, requirements live in one tool, the design model in another, and analysis scripts in a
  third, and people copy numbers between them by hand. When someone changes a number in one place,
  the others quietly go stale. A digital thread CONNECTS them, so data flows automatically:
    forward:   a requirement's number becomes the analysis setting (no retyping)
    backward:  every result can be traced to the requirement it checks, and every requirement to
               its model element, setting, result and tests
  When something drifts, the thread notices.

THE THREE INPUTS
  requirements.json            stands in for the requirements tool (e.g. Jama): WHAT must be true, in words
  windrunner_ground_ops.sysml  stands in for the system model (e.g. Genesys): the same, as checkable rules
  windrunner_strip_finder.py   the GIS screen (the "analysis/simulation" tool)

WHAT IT DOES (the PART numbers match the section headers below)
  1. Requirements quality: rule-based checks of the wording ("shall", vague words, two requirements
     in one, nothing measurable). Optional LLM pass suggests rewrites.
  2. Read the model: a small parser pulls each requirement's rule and "satisfy" links out of the .sysml.
  3. Model vs. text: does each rule's number match the requirement text? Does the land-cover list
     match what the GIS code uses?
  4. Model -> settings: build the GIS screen's settings FROM the model (strip length, slope, turbine
     distances), and record which requirement set each one. Change a number in the model, rerun,
     and the screen follows.
  5. Verification: check every modeled requirement against every site the screen found.
     check_run() does the same for any other run, e.g. the agent's pick in agent_tuner.py, which
     also takes its allowed setting ranges from this model.
  6. Test cases: one automatic test per modeled requirement, plus optional LLM-drafted tests that
     the harness checks (they must cite a real requirement and include its threshold).
  7. Traceability matrix and report: requirement -> model element -> setting -> result -> tests,
     with every gap and problem flagged.

WHERE THE LLM FITS: only in parts 1 (rewrites) and 6 (test drafts), and only AFTER every number has
been computed. Settings, verification and statuses are all plain code, so they come out the same
with or without the LLM (--no-llm).

Outputs: thread_report.md, traceability.csv, test_cases.json, thread_sites.png, thread_sites.csv

Run:
  python digital_thread.py            # uses the LLM if NVIDIA_API_KEY is set (in .env or the terminal)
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

# ============================================================================ PART 1: REQUIREMENTS QUALITY
# Simple word rules based on common requirements-writing guidance (INCOSE). They are a first pass:
# they catch obvious problems but can miss subtle ones. REQ-010's undefined "aircraft limits"
# passes, for example, because it has a number.
VAGUE_TERMS = ["adequate", "appropriate", "reasonable", "reasonably", "suitable", "sufficient", "as needed",
               "as required", "user-friendly", "easy", "fast", "quickly", "efficient", "robust", "flexible",
               "approximately", "minimize", "maximize", "if possible", "where possible", "etc", "and/or",
               "normal", "acceptable", "close to"]
WEAK_WORDS = ["should", "may", "might", "will", "could", "must"]   # INCOSE style: obligations use "shall"


def check_quality(req):
    """
    Return a list of plain-English problems with one requirement's wording (empty list = no problems).
    The checks, in order:
      - exactly one "shall"        none = a wish, not an obligation; two or more = split it
      - weak words                 "should", "may", ... make it optional
      - vague terms                "adequate", "suitable", ... can't be measured
      - "and have / and be / ..."  two requirements joined into one
      - no digit at all            performance and safety requirements need a number to test against
      - TBD / TBR                  "to be determined / reviewed": not finished yet
    """
    text = req["text"].lower()
    issues = []
    # \b means "word boundary", so "shall" is matched as a whole word, never inside a longer word.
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


# ============================================================================ PART 2: READ THE MODEL
def _block(text, open_brace_idx):
    """
    Return the text between a "{" and its MATCHING "}".
    A simple pattern can't do this, because blocks contain other blocks: a requirement's body holds
    "require constraint { ... }". So we count: +1 for every "{", -1 for every "}", and stop when
    the count gets back to 0. That "}" is the one that closes the block we started with.
    """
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
    """
    Read the .sysml text and return the modeled requirements, keyed by ID. For example:
      "REQ-001": {"id": "REQ-001", "def": "MinStripLength", "doc": "The airstrip shall ...",
                  "expr": "strip.lengthM >= 1830",
                  "constraint": {"attr": "strip.lengthM", "op": ">=", "value": 1830.0},
                  "satisfied_by": ["candidateSite.strip"]}

    This is a small pattern-based reader that understands only the few statements this demo uses,
    not full SysML. It doesn't skip comments, so model syntax inside a comment would be read as model.
    A real thread would read the model through the SysML tool's API instead.
    """
    defs = {}
    # Step 1: find every requirement definition header, e.g.  requirement def <'REQ-001'> MinStripLength {
    for m in re.finditer(r"requirement def <'([^']+)'>\s+(\w+)\s*\{", text):
        body = _block(text, m.end() - 1)                          # everything inside its { ... }
        doc = re.search(r"doc /\*(.*?)\*/", body, re.S)           # the text between doc /* and */
        c = re.search(r"require constraint\s*\{\s*(.*?)\s*\}", body, re.S)   # the rule inside its braces
        expr, con = (c.group(1).strip() if c else None), None
        # Step 2: split the rule into its three pieces, so code can use it.
        if expr:
            # Form 1, a comparison:  strip.lengthM >= 1830  ->  attr, op, value
            mm = re.fullmatch(r"([\w.]+)\s*(>=|<=|==|>|<)\s*(-?[\d.]+)", expr)
            if mm:
                con = {"attr": mm.group(1), "op": mm.group(2), "value": float(mm.group(3))}
            else:
                # Form 2, a list:  site.landCoverClass in (20, 30, 40, 60)  ->  attr, "in", [20, 30, 40, 60]
                mm = re.fullmatch(r"([\w.]+)\s+in\s+\(([^)]*)\)", expr)
                if mm:
                    con = {"attr": mm.group(1), "op": "in",
                           "value": sorted(float(v) for v in mm.group(2).split(","))}
        defs[m.group(2)] = {"id": m.group(1), "def": m.group(2), "doc": doc.group(1).strip() if doc else "",
                            "expr": expr, "constraint": con}
    # Step 3: the traceability links. These take two hops:
    #   requirement minStripLength : MinStripLength;        usage name -> definition name
    #   satisfy minStripLength by candidateSite.strip;      usage name -> responsible part
    # Joining the two gives: definition MinStripLength (REQ-001) is satisfied by candidateSite.strip.
    usages = dict(re.findall(r"requirement (\w+)\s*:\s*(\w+)\s*;", text))   # usage name -> def name
    satisfies = re.findall(r"satisfy (\w+) by ([\w.]+)\s*;", text)
    model = {}
    for d in defs.values():
        d["satisfied_by"] = [part for use, part in satisfies if usages.get(use) == d["def"]]
        model[d["id"]] = d
    return model


def load_model(path=MODEL_FILE):
    """
    Read and parse the system model file. A relative path is taken from this project's folder, so
    other scripts (agent_tuner.py, build_report.py) get the same model wherever they're run from.
    """
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path), encoding="utf-8") as f:
        return parse_model(f.read())


# ============================================================================ PART 3: MODEL VS. REQUIREMENT TEXT
def numbers_in(text):
    """Every number in a piece of text: "1,830 m at a 34:1 slope" -> [1830.0, 34.0, 1.0]."""
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def check_consistency(req, entry):
    """
    Problems where the model disagrees with the requirement text, or with the GIS code.
    Returns a list of problems (empty = consistent, or nothing to compare).

      Comparison rules (>=, <=, >, <): the model's number must appear somewhere in the text.
        REQ-003: the model says 1.2, the text only contains 1.0 -> flagged.
      The land-cover list: compared with the CODE's SUITABLE_LANDCOVER, because the text names land
        types in words ("water, wetland, forest...") rather than codes.
      "==" rules aren't compared: REQ-004's text has no "0" in it to compare with.

    It's a simple check with known limits: it asks whether the number appears ANYWHERE in the text,
    so a wrong value that happens to match another number in the same sentence would slip through,
    and a text written in different units (feet) would be flagged even if it agreed.
    """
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


# ============================================================================ PART 4: MODEL -> SCREEN SETTINGS
# The WIRING between the model's names and the GIS code's names. This hand-written table IS the
# integration: in a real digital thread, mapping one tool's names onto another's is most of the work.
# For each model attribute:
#   "setting"      which run() setting it drives                     (forward: requirement -> analysis)
#   "field"        which column of the results checks it             (backward: result -> requirement)
#   ">=" / "<="    for one attribute constrained from both sides, which setting each direction drives
#   "enforced_by"  something in the code that enforces it, when there's no setting or result to use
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
    """
    Build the GIS screen's settings from the model's rules. Returns (settings, provenance):
      settings    e.g. {"strip_length_m": 1830.0, "max_slope_pct": 1.5, ...}  -> passed to w.run()
      provenance  e.g. {"strip_length_m": "REQ-001", ...}: which requirement set each setting
    "Provenance" means where something came from. It's what lets the report say "Set by REQ-001".

    Settings the model doesn't mention (min_separation_m, top_n) keep the screen's defaults: they're
    screening choices, not requirements. The land-cover list is skipped here because it isn't a
    run() setting; part 3 checks it against the code instead.
    """
    settings, provenance = {}, {}
    for rid, entry in model.items():
        con = entry["constraint"]
        if not con or con["op"] == "in":
            continue
        info = ATTRIBUTE_MAP.get(con["attr"], {})
        # Most attributes have one "setting"; the turbine distance picks its setting by direction (>= or <=).
        key = info.get("setting") or info.get(con["op"])
        if key:
            settings[key] = con["value"]
            provenance[key] = rid
    return settings, provenance


# ============================================================================ PART 5: VERIFICATION
# Turns the operator text from the model (">=") into a real comparison: OPS[">="](1830, 1830) -> True.
OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt, "==": operator.eq}


def verify(model, sites, provenance, req_text=None, inconsistent=()):
    """
    Check every modeled requirement against the sites the screen found. Each gets a status:
      PASS / FAIL         the rule was checked against a result column for every site
      PASS (by design)    no result column to check, but the screen itself enforces the rule
                          (it never reports a site that breaks it)
      NO DATA             nothing to check, e.g. the screen found no sites
      NOT VERIFIED        no way to check it automatically
    For requirements where the model and text disagree (REQ-003), it also answers the what-if
    question: how many sites would pass under the TEXT's number instead?

    Worth knowing for an honest discussion: most of these checks confirm the thread's plumbing
    rather than give independent evidence. The screen already filters by length, turbine distance and
    blocked approaches, so REQ-001, 005, 006 and 004 pass by construction. Their checks prove the
    model's numbers really reached the screen. REQ-003 (end-to-end grade) is the one independent
    check: the screen never filters on it, it's measured afterwards.
    """
    results = {}
    enforced = set(provenance.values())          # requirements that set a screen setting
    req_text = req_text or {}
    for rid, entry in model.items():
        con = entry["constraint"]
        if not con:
            results[rid] = ("NOT VERIFIED", "model has no machine-readable constraint")
            continue
        info = ATTRIBUTE_MAP.get(con["attr"], {})
        field = info.get("field")
        if field and con["op"] in OPS:
            # There's a result column: check the rule for every site.
            vals = [s[field] for s in sites if s.get(field) is not None]
            if not vals:
                results[rid] = ("NO DATA", "no sites (or no values) to check")
                continue
            ok = sum(OPS[con["op"]](v, con["value"]) for v in vals)    # how many sites meet it (True counts as 1)
            status = "PASS" if ok == len(vals) else "FAIL"
            detail = f"{ok}/{len(vals)} sites meet {con['attr']} {con['op']} {con['value']:g}"
            # The what-if for a model/text disagreement: re-check using the text's number.
            text_nums = [n for n in numbers_in(req_text.get(rid, "")) if n != con["value"]]
            if rid in inconsistent and text_nums:
                alt = min(text_nums, key=lambda n: abs(n - con["value"]))   # the text's version of this threshold
                ok_alt = sum(OPS[con["op"]](v, alt) for v in vals)
                alt_s = f"{alt:.1f}" if alt == int(alt) and alt < 10 else f"{alt:g}"   # show "1.0", not "1"
                detail += f"; under the text's {alt_s} instead, {ok_alt}/{len(vals)} would pass"
            results[rid] = (status, detail)
        elif rid in enforced or info.get("enforced_by"):
            # No result column, but the screen enforces the rule, so every reported site meets it.
            how = info.get("enforced_by") or f"screen setting derived from {rid}"
            results[rid] = ("PASS (by design)", f"enforced by {how}; every reported site satisfies it")
        else:
            results[rid] = ("NOT VERIFIED", f"no automated check for {con['attr']}")
    return results


def check_run(model, settings, sites):
    """
    Check ANY run of the screen against the model's requirements, e.g. the trial the agent picked.
    verify() above is for the thread's own run, whose settings CAME FROM the model, so it can give
    REQ-002 "PASS (by design)". A run whose settings came from somewhere else (the agent) gets no such
    credit. Each requirement is checked against the sites' results where there's a column for it,
    and against the run's own settings where there isn't (REQ-002's slope limit has no column).
    Returns {requirement id: (status, detail)}, like verify().
    """
    results = verify(model, sites, provenance={})       # nothing assumed: check the sites themselves
    _, provenance = derive_settings(model)              # which screen setting each requirement controls
    for key, rid in provenance.items():
        if results[rid][0] != "NOT VERIFIED" or key not in settings:
            continue                                     # already checked against the sites
        con = model[rid]["constraint"]
        ok = OPS[con["op"]](settings[key], con["value"])
        results[rid] = ("PASS (by design)" if ok else "FAIL",
                        f"the run's {key} was {settings[key]:g}, "
                        f"{'within' if ok else 'looser than'} {con['attr']} {con['op']} {con['value']:g}")
    return results


# ============================================================================ PART 6: TEST CASES
def template_tests(model):
    """
    One automated test per modeled requirement, written by code straight from its rule.
    No LLM: the same model always gives the same tests. Example for REQ-001:
      procedure: "Run the screen with model-derived settings; read 'strip_length_m' for every reported site."
      pass:      "Every site has strip_length_m >= 1830."
    """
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


# The LLM's instructions for drafting tests. Asking for "notes" on vague requirements makes it say
# what's unclear instead of inventing details; the exact JSON shape makes the reply checkable.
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
    """
    The LLM drafts tests; the harness checks every one. Returns (accepted, rejected).

    What the LLM sees: one line per requirement, built here, with the words AND the model's rule
    side by side, e.g.
      - REQ-003 (Maximum end-to-end grade): ...shall not exceed 1.0% ...  [model constraint: ... <= 1.2]
    It never sees the files themselves.

    A drafted test is REJECTED if it:
      - is missing a test_id, requirement_id, procedure or pass_criteria
      - cites a requirement that doesn't exist (e.g. an invented REQ-999)
      - leaves its requirement's threshold out of the pass criteria
        (e.g. "N/A - pending clarification" for REQ-010, whose text says 95%)
    Accepted tests are labeled "needs engineer review": passing these checks doesn't make a test correct.
    The threshold check is loose, too: any number from the requirement counts, and a requirement
    with no numbers at all (REQ-008, REQ-009) accepts any criteria.
    """
    lines = []
    for r in reqs:
        con = model.get(r["id"], {}).get("expr")
        lines.append(f'- {r["id"]} ({r["name"]}): {r["text"]}' + (f"  [model constraint: {con}]" if con else ""))
    reply = chat([{"role": "user", "content": TEST_PROMPT + "\n".join(lines)}], temperature=0.2)
    # Pull the JSON out of the reply (from the first "{" to the last "}"); a broken reply means no drafts.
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
            # The threshold check: the pass criteria must contain at least one of the numbers this
            # requirement is about (from its text, plus the model's value).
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


# The LLM's instructions for rewrites. "[TBD: ...]" stops it from inventing numbers: deciding the
# actual value (how close to a road, what bearing strength) is an engineering decision, not the LLM's.
QUALITY_PROMPT = """You review engineering requirements. For each requirement below, which has wording problems,
suggest one rewritten version that is singular, uses "shall", and is measurable. Where a number is needed but
unknown, write [TBD: what must be decided] instead of inventing one. Reply with ONLY JSON:
{"suggestions": [{"id": "REQ-008", "suggested_text": "...", "note": "..."}]}

Requirements and the problems found:
"""


def llm_rewrites(reqs, quality, chat):
    """
    Ask the LLM to suggest rewrites for the requirements that part 1 flagged, sending each one's text
    and its problems. Keeps only suggestions for a flagged ID that actually contain text.
    The suggestions are only SHOWN in the report. Nothing changes the requirements: an engineer decides.
    That matters, because the harness can't judge meaning: in one run the REQ-008 rewrite kept the
    roads part and silently dropped the drainage part.
    """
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


# ============================================================================ PART 7: TRACEABILITY MATRIX AND REPORT
def build_trace(reqs, model, quality, consistency, provenance, verification, tests):
    """
    The traceability matrix: one row per requirement, following its thread end to end:
      requirement -> model element -> satisfied by -> rule -> setting it drives -> verification -> tests
    and one overall status, built from these flags:
      INCONSISTENT       the model and the text disagree (part 3)
      FAILING            at least one site breaks the rule (part 5)
      NEEDS REWRITE      the wording has problems (part 1)
      GAP: not in model  there's no model element for it at all
      GAP: not verified  it's modeled, but nothing checked it
      OK                 none of the above
    """
    # Flip provenance around: setting -> requirement becomes requirement -> its settings.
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
            "tests": sum(t["requirement_id"] == rid for t in tests),    # template tests + accepted LLM drafts
            "status": overall,
        })
    return rows


def write_report(path, reqs, quality, rewrites, consistency, settings, provenance, stats, verification,
                 tests, rejected, rows):
    """
    Write thread_report.md. Its sections follow the parts of this file:
    summary, 1 quality (+ LLM rewrites), 2 model vs. text, 3 settings from the model, 4 verification,
    5 test cases, 6 traceability matrix, 7 what needs attention (a to-do item for every non-OK row).
    It only formats results that were already computed; nothing new is calculated here.
    """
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


# ============================================================================ MAIN: THE THREAD, IN ORDER
def main():
    """Run the whole thread: read, check, derive settings, run the screen, verify, test, trace, report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true", help="skip the LLM steps (rules only)")
    args = ap.parse_args()

    # Read both sources: the requirement words and the model's rules.
    with open(REQ_FILE) as f:
        reqs = json.load(f)["requirements"]
    model = load_model()
    print(f"Loaded {len(reqs)} requirements and {len(model)} modeled requirements")

    # Parts 1 and 3: check the wording, and check the model against the words.
    quality = {r["id"]: check_quality(r) for r in reqs}
    consistency = {r["id"]: check_consistency(r, model.get(r["id"])) for r in reqs}

    # Part 4, the thread itself: the model's numbers become the screen's settings, and the screen runs.
    settings, provenance = derive_settings(model)
    print("Screen settings from the model:", settings)
    prep = w.prepare()
    sites, stats, fits = w.run(prep, settings)
    w.save_outputs(prep["dem"], fits, sites, prep["xs"], prep["ys"], prep["turbines"],
                   png="thread_sites.png", csv="thread_sites.csv")
    # Part 5: check every modeled requirement against what the screen found.
    verification = verify(model, sites, provenance, req_text={r["id"]: r["text"] for r in reqs},
                          inconsistent={rid for rid, p in consistency.items() if p})

    # Part 6: the automatic tests, then (optionally) the LLM's drafts and rewrites.
    # Everything above is already computed, so the LLM can't change any result, only add drafts.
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

    # Part 7: the traceability matrix, the test file, and the report.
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
