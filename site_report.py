"""
Turn the ranked site table into a written report an engineer can read.
(Run order: step 3 in README.md, after windrunner_strip_finder.py.)

THE RULE: the code computes every number and every comparison; the LLM only explains them.
LLMs sometimes invent numbers that look right, so the rule is enforced in four ways:
  1. The prompt tells the model to use only numbers from the data (see SYSTEM below).
  2. After the model writes the report, a NUMBER CHECK pulls every number out of the text and
     confirms it exists in the input data (allowing rounding and m -> km). Anything it can't
     match is listed at the bottom of the report for a person to review.

The number check has a blind spot: it confirms each number EXISTS in the data, not that the
sentence uses it correctly. A real report called 1,696 m "lower" than 1,649 m, and every number
in it passed. So two more steps cover comparisons:
  3. The code works out the comparisons itself (who is closest, highest, flattest..., and the full
     order) and hands them to the model as facts, instead of letting it compare 15 numbers itself.
  4. A COMPARISON CHECK flags ranges that aren't the real range, "most/least" claims whose value
     isn't the real extreme, and "higher/lower than" claims whose numbers say the opposite.
A vague claim with no number to test ("relatively distant turbines") still gets through, so an
engineer still reads the text.

Inputs (made by windrunner_strip_finder.py, in the same folder):
  windrunner_candidates.csv   ranked sites
  run_settings.json           settings and summary stats for that run
  site_notes.txt   (optional) your own notes, one per line, like:   2: county road crosses the north end
Output:
  site_report.md

Run:
  python site_report.py
"""

import json
import os
import re
import time

import pandas as pd

import llm
import windrunner_strip_finder as w

# ============================================================================= WHAT THE MODEL IS TOLD
# The model can't guess what a column like "end_to_end_grade_pct" means, so we explain every
# column. Without this it would have to guess, and guesses turn into confident mistakes.
DATA_DICTIONARY = """\
rank                  1 = best. Sites are ranked by mean_slope_pct (flatter is better).
x, y                  site center in UTM zone 13N meters (easting, northing)
lon, lat              site center in degrees
angle_deg             internal orientation code (ignore; use true_heading_deg / approx_runway)
true_heading_deg      runway direction as a compass bearing, 0-180 (true north, not magnetic)
approx_runway         approximate runway name from the heading, e.g. 10/28 (real names use magnetic heading)
mean_slope_pct        average ground slope under the whole 1,830 m x 90 m strip, percent
end_to_end_grade_pct  elevation difference between the two runway ends divided by length, percent
elevation_m           average ground elevation of the two runway ends, meters
nearest_turbine_m     distance from the strip center to the closest wind turbine, meters
part77_penetrations   turbines that poke through the simplified approach surface (0 = clear)
ground_p95_slope_pct  slope of the roughest 5% of the strip, re-measured with USGS bare-earth 10 m data
ground_check          "flat" if that ground is at least as flat as a typical real runway, "rough" if not
                      (a rough site needs a closer look before anyone relies on it)
"""

# Giving the model the known limits up front means its "What this screen cannot tell us" section
# repeats real limits instead of inventing its own.
LIMITATIONS = """\
- Elevation is the 30 m Copernicus GLO-30 surface model (includes buildings and trees), smoothed over 90 m;
  too coarse for engineering. The ground_check column re-measures each site with finer bare-earth data.
- Land cover is ESA WorldCover 2021 at 10 m, resampled to 30 m; narrow roads are often missed.
- No soil bearing strength, drainage, flood zones, wetlands, land ownership, roads, power lines, or airspace data yet.
- Runway orientation was chosen for flatness, not for prevailing winds.
- The approach-surface dimensions are approximate, not the exact FAA Part 77 values.
- No earthwork (cut-and-fill) estimate; sites are screened as-is.
- Aircraft performance at this elevation and temperature is not modeled.
"""

# The system message: who the model is, the rules, and the exact report structure.
# Fixing the sections makes every report comparable and easy to scan.
SYSTEM = """You are a GIS analyst assistant helping aerospace engineers screen candidate sites for a
1,830 m (6,000 ft) semi-prepared airstrip for a very large cargo aircraft, near wind farms.

Rules you must follow:
1. Use ONLY numbers that appear in the data provided. Do not calculate new numbers, estimate, or invent any.
   You may round, and you may convert meters to kilometers.
2. Do not state facts about the locations that are not in the data or the analyst notes
   (no claims about specific roads, towns, owners, or weather unless given).
3. Be specific: cite site ranks and the values that support each point.
4. Be honest about uncertainty and point out where the data cannot answer a question.
5. For any claim that a site is the most or least of something (closest, highest, flattest...), or that one
   value is higher or lower than another, use the "Facts computed by the code" below. Don't compare the
   numbers yourself.
"""

# The report's sections, written ONE AT A TIME: (heading, what goes in it). Asking for the whole report
# in one call sometimes made the model think until it ran out of room and write nothing; a section is
# a smaller job, and if one fails, only that section is retried (see llm.chat's fallback).
SECTIONS = [
    ("Summary", "3-4 sentences"),
    ("Site-by-site notes", "one short paragraph per site"),
    ("Trade-offs between the top sites", "one paragraph"),
    ("What this screen cannot tell us", "one paragraph"),
    ("Recommended next checks", "a short numbered list"),
]
NO_THINKING_NOTE = ("_(The model ran out of thinking room twice here, so this section was written with "
                    "thinking off, which makes more mistakes. The checks below cover it like the rest.)_")


def load_inputs(folder="."):
    """Read the sites table, plus the run settings and your notes if those files exist."""
    df = pd.read_csv(os.path.join(folder, "windrunner_candidates.csv"))
    settings = {}
    p = os.path.join(folder, "run_settings.json")
    if os.path.exists(p):
        with open(p) as f:
            settings = json.load(f)
    notes = ""
    p = os.path.join(folder, "site_notes.txt")
    if os.path.exists(p):
        with open(p) as f:
            notes = f.read().strip()
    return df, settings, notes


# The columns people compare sites by, with the words for each end: (what it is, low end, high end).
RANKED_COLUMNS = {
    "nearest_turbine_m": ("distance to the nearest turbine", "closest to a turbine",
                          "farthest from turbines"),
    "elevation_m": ("elevation", "lowest", "highest"),
    "mean_slope_pct": ("mean slope", "flattest", "steepest"),
    "end_to_end_grade_pct": ("end-to-end grade", "smallest grade", "largest grade"),
    "ground_p95_slope_pct": ("roughest 5% of the ground (bare-earth)", "smoothest", "roughest"),
}


def ranking_facts(df):
    """
    The comparisons, done by the code: for each column, which site is at each end and the full order.
    The LLM got these wrong when it had to compare 15 numbers itself (e.g. it called 1,696 m "lower"
    than 1,649 m), so it is handed the answers instead.
    """
    lines = []
    for col, (what, low, high) in RANKED_COLUMNS.items():
        if col not in df.columns:
            continue
        ordered = df.sort_values([col, "rank"])
        first, last = ordered.iloc[0], ordered.iloc[-1]
        order = ", ".join(str(r) for r in ordered["rank"])
        lines.append(f"- {what}: {low} is rank {first['rank']} ({first[col]:g}), {high} is rank "
                     f"{last['rank']} ({last[col]:g}). From {low} to {high}: ranks {order}.")
    if "ground_check" in df.columns:
        rough = ", ".join(str(r) for r in df.loc[df["ground_check"] == "rough", "rank"]) or "none"
        lines.append(f"- sites the ground check flags as rough: ranks {rough}.")
    return "\n".join(lines)


def section_instruction(heading, what):
    return (f"\nWrite ONLY this one section of the report, in Markdown. Start with exactly this heading:\n"
            f"## {heading}\nLength: {what}.\n")


def build_messages(df, settings, notes, section=SECTIONS[0]):
    """
    Build the two messages sent to the model: the system message (rules) and one user message
    holding everything it needs: the table, what each column means, the settings, the known
    limits, and your notes.
    """
    # Only the columns the report needs. x, y and angle_deg are left out because they're internal
    # numbers that would only distract the model.
    cols = ["rank", "approx_runway", "true_heading_deg", "mean_slope_pct", "end_to_end_grade_pct",
            "elevation_m", "nearest_turbine_m", "part77_penetrations", "ground_p95_slope_pct",
            "ground_check", "lat", "lon"]
    # lat/lon rounded to 5 decimals (about 1 m): precise enough, with fewer digits to copy wrongly.
    table = df[[c for c in cols if c in df.columns]].round({"lat": 5, "lon": 5}).to_csv(index=False)
    user = (f"Ranked candidate sites (CSV):\n{table}\n"
            f"Column meanings:\n{DATA_DICTIONARY}\n"
            f"Facts computed by the code (use these for every most/least and higher/lower claim):\n"
            f"{ranking_facts(df)}\n\n"
            f"Settings and summary for this run (JSON):\n{json.dumps(settings, indent=2)}\n\n"
            f"Known limitations of this screen:\n{LIMITATIONS}\n"
            f"Analyst notes from checking satellite imagery (may be empty):\n{notes or '(none)'}\n\n"
            "Write the report now.")
    system = SYSTEM + section_instruction(*section) + lessons_section()
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


LESSONS_FILE = "lessons.json"


def approved_lessons(path=LESSONS_FILE):
    """The lessons an engineer approved through feedback_loop.py. Proposed or rejected ones never count."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lessons = json.load(f)["lessons"]
    return [x["text"] for x in lessons if x["status"] == "approved"]


def lessons_section(path=LESSONS_FILE):
    """Approved lessons as extra rules for the system message ('' if there are none)."""
    lessons = approved_lessons(path)
    if not lessons:
        return ""
    rules = "\n".join(f"- {text}" for text in lessons)
    return f"\nLessons from engineer review of earlier reports (follow these too):\n{rules}\n"


# ============================================================================= THE NUMBER CHECK
# A pattern that finds numbers in text: 1,830 / 0.501 / -3 / 2021.
# The (?<![\w.]) part means "not glued to a letter, digit or dot in front", so a number is matched
# whole and not as a fragment of a longer token.
NUM_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def allowed_numbers(df, settings, notes=""):
    """
    The set of every number the report is allowed to use:
      - every value in every column of the sites table
      - the numbers in runway names ("10/28" -> 10 and 28)
      - every number in run_settings.json
      - every number in your notes
      - a few constants that describe the method (1,830 m, 6,000 ft, 90 m wide, 30 m grid, Part 77, ...)
      - each of those divided by 1,000, so "2.97 km" is accepted for 2,970 m
    """
    vals = set()
    for col in df.columns:
        if col == "approx_runway":
            for name in df[col].astype(str):
                vals.update(float(p) for p in name.split("/") if p.isdigit())
            continue
        for v in pd.to_numeric(df[col], errors="coerce").dropna():   # non-numbers are skipped
            vals.add(float(v))

    def walk(obj):
        """Collect every number in the settings, however deeply the dicts are nested."""
        if isinstance(obj, dict):
            for v in obj.values():
                walk(v)                 # a function calling itself: go one level deeper
        # Skip True/False: in Python they count as the numbers 1 and 0, but they aren't data values.
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            vals.add(float(obj))
    walk(settings)
    vals.update(float(m.replace(",", "")) for m in NUM_RE.findall(notes))
    # constants that describe the method itself: strip length (m and ft), width, grid size,
    # 10 km, the land-cover year, Part 77, UTM zone 13, the 34:1 slope, 3,048 m ramp, number of sites
    vals.update([w.STRIP_LENGTH_M, 6000, w.STRIP_WIDTH_M, w.RES_M, 10, 2021, 77, 13, w.APPROACH_SLOPE,
                 w.APPROACH_LEN_M, len(df)])
    vals |= {v / 1000 for v in vals}            # meters -> kilometers
    return vals


def unverified_numbers(text, allowed):
    """
    Find the numbers in the report that don't match any allowed number.
    Returns a list of (number, surrounding text) pairs, so a person can see where each one appeared.

    How close counts as a match depends on how the report wrote the number:
      "0.5"   (1 decimal)   matches anything from 0.45 to 0.55, so a rounded 0.501 passes
      "2,970" (no decimals) matches 2969.5 to 2970.5
    """
    bad = []
    for m in NUM_RE.finditer(text):
        raw = m.group().replace(",", "")
        n = float(raw)
        # Whole numbers 0-20 are skipped: they're mostly ranks ("Rank 3"), list numbers and counts.
        # The trade-off: an invented small number like 12 would slip through.
        if n.is_integer() and 0 <= n <= 20:
            continue
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        tol = 0.5 * 10 ** (-decimals) + 1e-9      # "0.5" matches 0.501; "2,970" matches 2970
        # max(tol, ...) adds a tiny relative margin for computer rounding on very large numbers.
        if not any(abs(n - a) <= max(tol, 1e-6 * abs(a)) for a in allowed):
            start = max(0, m.start() - 40)       # keep 40 characters on each side as context
            bad.append((raw, text[start:m.end() + 40].replace("\n", " ")))
    return bad


# ============================================================================= THE COMPARISON CHECK
# The number check's blind spot is a real number used in a wrong comparison. This check catches two
# kinds of those, using the same table:
#   a range that isn't the real range   "turbines from 1,465 m to 9,961 m" (the closest is 1,006 m)
#   a backwards comparison              "1,696 m ... lower than 1,649 m"
# It can't check a claim with no numbers in it ("rank 1 has the greatest clearance"); the facts
# handed to the model are what prevent those.
# A number WITH a unit: 1,649.4 m or 0.401%. It must not start inside another number: without that,
# "lowest elevation at 1584 m" was read as the word "158" and the value "4 m".
VALUE = r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s?(%|km|m)(?![a-z])"
VALUE_RE = re.compile(VALUE)
RANGE_RE = re.compile(rf"\b(?:from|between)\s+{VALUE}(?:\s*\(ranks?[^)]*\))?\s+(?:to|and)\s+{VALUE}", re.I)
# "Most/least" words, and whether they mean the low or the high end of a column. "nearest" is left out
# on purpose: "nearest turbine 2,970 m" is the column's name, not a claim.
LOWEST_WORDS = ("closest", "lowest", "flattest", "smallest", "smoothest", "least", "shortest")
HIGHEST_WORDS = ("farthest", "furthest", "most distant", "highest", "steepest", "largest", "roughest",
                 "greatest", "longest")
# The word, up to 4 more words ("lowest end-to-end grade"), then the value, as in "(0.19%)".
EXTREME_WORDS = "|".join(LOWEST_WORDS + HIGHEST_WORDS)
EXTREME_RE = re.compile(rf"\b({EXTREME_WORDS})\b(?:\s+[\w-]+){{0,4}}\s*\(?{VALUE}", re.I)
LOWER_WORDS = ("lower", "smaller", "less", "fewer", "closer", "shorter", "flatter", "smoother")
HIGHER_WORDS = ("higher", "larger", "greater", "more", "farther", "further", "longer", "steeper", "rougher")
COMPARISON_RE = re.compile(r"\b(" + "|".join(LOWER_WORDS + HIGHER_WORDS) + r")\b(.*?)\bthan\b(.*)", re.I)
CLAUSE_RE = re.compile(r"(?<=[.;:,])\s+")    # clauses end at ". " "; " ": " ", " (not the comma in 1,649)


def same_value(raw, value):
    """True if a number as written ("0.5", "2,970") matches a data value, allowing for its rounding."""
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    return abs(float(raw.replace(",", "")) - value) <= 0.5 * 10 ** (-decimals) + 1e-9


def wrong_range(text, df):
    """Ranges like 'from A to B' where A and B are one column's values but not its lowest and highest."""
    bad = []
    for m in RANGE_RE.finditer(text):
        a, b = m.group(1), m.group(3)
        for col in RANKED_COLUMNS:
            values = df[col].dropna() if col in df.columns else []
            both_in_column = any(same_value(a, v) for v in values) and any(same_value(b, v) for v in values)
            if both_in_column and not (same_value(a, values.min()) and same_value(b, values.max())):
                bad.append((m.group(), f"the real range of {col} is {values.min():g} to {values.max():g}"))
                break
    return bad


def backwards_comparison(clause):
    """True if a clause like 'A ... lower than B' has numbers that say the opposite (same units only)."""
    m = COMPARISON_RE.search(clause)
    if not m:
        return False
    word = m.group(1).lower()
    left = VALUE_RE.findall(clause[:m.start(3)].rsplit("than", 1)[0])
    right = VALUE_RE.findall(m.group(3))
    pairs = [(float(a.replace(",", "")), float(b.replace(",", "")))
             for a, unit_a in left for b, unit_b in right if unit_a == unit_b]
    if not pairs:
        return False
    holds = all(a < b for a, b in pairs) if word in LOWER_WORDS else all(a > b for a, b in pairs)
    return not holds


def wrong_extremes(text, df):
    """
    Claims like 'the most distant turbine (9,648 m)' where the value isn't that column's extreme.
    A value found in several columns only counts as wrong if it's the extreme of none of them.
    Claims limited to a group ("among the top four") are skipped: the group can't be known for sure.
    """
    bad = []
    for clause in CLAUSE_RE.split(text):
        if "among" in clause.lower():
            continue
        for m in EXTREME_RE.finditer(clause):
            word, raw = m.group(1).lower(), m.group(2)
            # "ordered from smallest to largest are ranks 3 (0.024%), ..." reads out an order, it
            # doesn't call rank 3 the largest. (That wording comes from the facts the code hands over.)
            reads_out_an_order = re.search(r"\bto\s*$", clause[:m.start()], re.I)
            if reads_out_an_order:
                continue
            ends = []          # the end this claim names, for each column holding the value
            for col in RANKED_COLUMNS:
                values = df[col].dropna() if col in df.columns else []
                if any(same_value(raw, v) for v in values):
                    ends.append((col, values.min() if word in LOWEST_WORDS else values.max()))
            if ends and not any(same_value(raw, end) for _, end in ends):
                col, end = ends[0]
                bad.append((m.group(), f"the {word} {col} is {end:g}"))
    return bad


def wrong_comparisons(text, df):
    """Every wrong range, extreme and backwards comparison in the report, as (part, why) pairs."""
    bad = wrong_range(text, df) + wrong_extremes(text, df)
    for clause in CLAUSE_RE.split(text):
        if backwards_comparison(clause):
            bad.append((clause.strip(), "the numbers say the opposite"))
    return bad


def check_sections(report, df, settings, notes):
    """The number check and the comparison check, as the text that goes under the report."""
    bad = unverified_numbers(report, allowed_numbers(df, settings, notes))
    check = "\n\n---\n## Number check\n"
    if bad:
        check += (f"{len(bad)} number(s) in this report could not be matched to the input data. "
                  "Review them before trusting the report:\n\n")
        check += "\n".join(f"- **{n}** in: \"...{ctx}...\"" for n, ctx in bad)
    else:
        check += ("Every number in this report matches a value in the input data "
                  "(allowing rounding and m to km).")
    wrong = wrong_comparisons(report, df)
    check += "\n\n## Comparison check\n"
    if wrong:
        check += f"{len(wrong)} comparison(s) in this report contradict the data:\n\n"
        check += "\n".join(f"- \"{part}\": {why}" for part, why in wrong)
    else:
        check += "No range or higher/lower comparison in this report contradicts the data."
    return check, len(bad), len(wrong)


def write_sections(df, settings, notes, chat=llm.chat):
    """
    The report, one section per call, with all the calls sent at once. The sections don't depend on
    each other, and the time is spent waiting for the model, so the report takes as long as its
    slowest section instead of all of them added up (about 1 minute instead of 4).
      - A section written with thinking off (llm.chat's last fallback) is marked.
      - If the service refuses calls for coming too many at once, those sections are written again,
        one at a time.
      - If a section can't be written at all, llm.chat stops the program, so the old site_report.md
        is kept rather than replaced by a report with a hole in it.
    """
    from concurrent.futures import ThreadPoolExecutor

    from openai import RateLimitError

    def write(section):
        start = time.time()
        text = chat(build_messages(df, settings, notes, section), temperature=0.2).strip()
        if chat is llm.chat and llm.wrote_without_thinking():     # read in the same thread as the call
            text += "\n\n" + NO_THINKING_NOTE
        # The report takes as long as its slowest section, so say which one that was.
        print(f"  {section[0]}: done in {time.time() - start:.0f} s")
        return text

    def write_or_wait(section):
        try:
            return write(section)
        except RateLimitError:
            return None              # too many calls at once: written again below, on its own

    print(f"  writing all {len(SECTIONS)} sections at once ...")
    with ThreadPoolExecutor(max_workers=len(SECTIONS)) as pool:
        parts = list(pool.map(write_or_wait, SECTIONS))      # map keeps the sections in order
    for i, section in enumerate(SECTIONS):
        if parts[i] is None:
            print(f"  {section[0]}: refused (too many calls at once); writing it on its own ...")
            parts[i] = write(section)
    return "\n\n".join(parts)


def main():
    """Load the inputs, ask the model for the report, check its numbers, and save site_report.md."""
    df, settings, notes = load_inputs()
    print(f"Writing a report for {len(df)} sites with {llm.DEFAULT_MODEL}, section by section ...")
    report = write_sections(df, settings, notes)

    # The report is saved even when a check fails: the checks FLAG problems for a person to review,
    # they don't block the report.
    check, n_bad, n_wrong = check_sections(report, df, settings, notes)
    with open("site_report.md", "w", encoding="utf-8") as f:
        f.write("# WindRunner airstrip screen: site report\n\n" + report + check + "\n")
    print(f"Saved site_report.md - {n_bad} unverified number(s), {n_wrong} wrong comparison(s)")


if __name__ == "__main__":
    main()
