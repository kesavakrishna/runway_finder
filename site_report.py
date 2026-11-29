"""
Turn the ranked site table into a written report an engineer can read.
(Run order: step 3 in README.md, after windrunner_strip_finder.py.)

THE RULE: the code computes every number; the LLM only explains and compares them.
LLMs sometimes invent numbers that look right, so the rule is enforced in two ways:
  1. The prompt tells the model to use only numbers from the data (see SYSTEM below).
  2. After the model writes the report, a NUMBER CHECK pulls every number out of the text and
     confirms it exists in the input data (allowing rounding and m -> km). Anything it can't
     match is listed at the bottom of the report for a person to review.

The check has a blind spot: it confirms each number EXISTS in the data, not that the sentence
uses it correctly. "Rank 3 has the steepest slope (0.678%)" passes, because 0.678 is a real
value, even though Rank 4 is steeper. So an engineer still reads the text.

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

Write the report in Markdown with these sections:
## Summary (3-4 sentences)
## Site-by-site notes (one short paragraph per site)
## Trade-offs between the top sites
## What this screen cannot tell us
## Recommended next checks (a short numbered list)
"""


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


def build_messages(df, settings, notes):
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
            f"Settings and summary for this run (JSON):\n{json.dumps(settings, indent=2)}\n\n"
            f"Known limitations of this screen:\n{LIMITATIONS}\n"
            f"Analyst notes from checking satellite imagery (may be empty):\n{notes or '(none)'}\n\n"
            "Write the report now.")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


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


def main():
    """Load the inputs, ask the model for the report, check its numbers, and save site_report.md."""
    df, settings, notes = load_inputs()
    print(f"Writing a report for {len(df)} sites with {llm.DEFAULT_MODEL} ...")
    report = llm.chat(build_messages(df, settings, notes), temperature=0.2)

    bad = unverified_numbers(report, allowed_numbers(df, settings, notes))
    # The report is saved even when numbers fail: the check FLAGS them for a person to review,
    # it doesn't block the report.
    check = "\n\n---\n## Number check\n"
    if bad:
        check += (f"{len(bad)} number(s) in this report could not be matched to the input data. "
                  "Review them before trusting the report:\n\n")
        check += "\n".join(f"- **{n}** in: \"...{ctx}...\"" for n, ctx in bad)
    else:
        check += "Every number in this report matches a value in the input data (allowing rounding and m to km)."

    with open("site_report.md", "w", encoding="utf-8") as f:
        f.write("# WindRunner airstrip screen: site report\n\n" + report + check + "\n")
    print("Saved site_report.md", "-", f"{len(bad)} unverified number(s)" if bad else "number check passed")


if __name__ == "__main__":
    main()
