"""
Step 5: turn the ranked site table into a written report an engineer can read.

The rule: the code computes every number; the LLM only explains and compares them.
To enforce that, after the LLM writes the report, a "number check" pulls every number out of the
text and confirms it exists in the input data (allowing simple rounding and m -> km). Anything it
can't match is listed at the bottom of the report for a human to review.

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
"""

LIMITATIONS = """\
- Elevation is the 30 m Copernicus GLO-30 surface model (includes buildings and trees); too coarse for engineering.
- Land cover is ESA WorldCover 2021 at 10 m, resampled to 30 m; narrow roads are often missed.
- No soil bearing strength, drainage, flood zones, wetlands, land ownership, roads, power lines, or airspace data yet.
- Runway orientation was chosen for flatness, not for prevailing winds.
- The approach-surface dimensions are approximate, not the exact FAA Part 77 values.
- No earthwork (cut-and-fill) estimate; sites are screened as-is.
- Aircraft performance at this elevation and temperature is not modeled.
"""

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
    cols = ["rank", "approx_runway", "true_heading_deg", "mean_slope_pct", "end_to_end_grade_pct",
            "elevation_m", "nearest_turbine_m", "part77_penetrations", "lat", "lon"]
    table = df[[c for c in cols if c in df.columns]].round({"lat": 5, "lon": 5}).to_csv(index=False)
    user = (f"Ranked candidate sites (CSV):\n{table}\n"
            f"Column meanings:\n{DATA_DICTIONARY}\n"
            f"Settings and summary for this run (JSON):\n{json.dumps(settings, indent=2)}\n\n"
            f"Known limitations of this screen:\n{LIMITATIONS}\n"
            f"Analyst notes from checking satellite imagery (may be empty):\n{notes or '(none)'}\n\n"
            "Write the report now.")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


# ----------------------------------------------------------------------------- number check
NUM_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def allowed_numbers(df, settings, notes=""):
    """Every number the report is allowed to use, plus simple derived forms."""
    vals = set()
    for col in df.columns:
        if col == "approx_runway":
            for name in df[col].astype(str):
                vals.update(float(p) for p in name.split("/") if p.isdigit())
            continue
        for v in pd.to_numeric(df[col], errors="coerce").dropna():
            vals.add(float(v))

    def walk(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            vals.add(float(obj))
    walk(settings)
    vals.update(float(m.replace(",", "")) for m in NUM_RE.findall(notes))
    # constants that describe the method itself
    vals.update([w.STRIP_LENGTH_M, 6000, w.STRIP_WIDTH_M, w.RES_M, 10, 2021, 77, 13, w.APPROACH_SLOPE,
                 w.APPROACH_LEN_M, len(df)])
    vals |= {v / 1000 for v in vals}            # meters -> kilometers
    return vals


def unverified_numbers(text, allowed):
    """Numbers in the text that don't match anything allowed (after rounding)."""
    bad = []
    for m in NUM_RE.finditer(text):
        raw = m.group().replace(",", "")
        n = float(raw)
        if n.is_integer() and 0 <= n <= 20:      # ranks, counts, list numbers
            continue
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        tol = 0.5 * 10 ** (-decimals) + 1e-9      # "0.5" matches 0.501; "2,970" matches 2970
        if not any(abs(n - a) <= max(tol, 1e-6 * abs(a)) for a in allowed):
            start = max(0, m.start() - 40)
            bad.append((raw, text[start:m.end() + 40].replace("\n", " ")))
    return bad


def main():
    df, settings, notes = load_inputs()
    print(f"Writing a report for {len(df)} sites with {llm.DEFAULT_MODEL} ...")
    report = llm.chat(build_messages(df, settings, notes), temperature=0.2)

    bad = unverified_numbers(report, allowed_numbers(df, settings, notes))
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
