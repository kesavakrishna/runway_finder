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
     isn't the real extreme, and "higher/lower than" claims whose numbers say the opposite. It also
     checks counts, "all sites" claims and each site's flat/rough and dry/wet verdict (group_claims.py).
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
import sys
import time

import pandas as pd

import group_claims
import llm
import place
import windrunner_strip_finder as w

# ============================================================================= WHAT THE MODEL IS TOLD
# The model can't guess what a column like "end_to_end_grade_pct" means, so we explain every
# column. Without this it would have to guess, and guesses turn into confident mistakes.
DATA_DICTIONARY = """\
rank                  1 = best. Sites are ranked by mean_slope_pct (flatter is better).
x, y                  site center in UTM meters (easting, northing)
lon, lat              site center in degrees
angle_deg             internal orientation code (ignore; use true_heading_deg / approx_runway)
true_heading_deg      runway direction as a compass bearing, 0-180 (true north, not magnetic)
approx_runway         approximate runway name from the heading, e.g. 10/28 (real names use magnetic heading)
mean_slope_pct        average ground slope under the whole 1,830 m x 90 m strip, percent
end_to_end_grade_pct  elevation difference between the two runway ends divided by length, percent
elevation_m           average ground elevation of the two runway ends, meters
nearest_turbine_m     distance from the strip center to the closest wind turbine, meters
part77_penetrations   turbines that poke through the simplified approach surface (0 = clear)
wind_coverage_pct     % of hours (5 years at the area's airport) with a crosswind of 20 knots or less
ground_p95_slope_pct  slope of the roughest 5% of the strip, re-measured with USGS bare-earth 10 m data
ground_earthwork_m3   rough earth to cut and fill to grade the strip (bare-earth data); a cost comparison
ground_check          "flat" if that ground is at least as flat as a typical real runway, "rough" if not
                      (a rough site needs a closer look before anyone relies on it)
soil_main             the soil under most of the strip (USDA soil survey)
soil_wet_pct          % of the strip on soil that floods or ponds in at least 5% of years
soil_unsurveyed_pct   % of the strip the soil survey couldn't rate
soil_check            "wet" if more than 5% of the strip floods or ponds, "unsurveyed" if more than 5% is
                      unrated, otherwise "dry" (a wet site is a serious concern, however flat it is)
soil_weak_pct         % of the strip on soil USDA rates "very limited" for unpaved roads (low strength etc.)
soil_strength         "weak" if more than 5% is, else "firm" (a first screen, not a bearing test)
soil_aashto           engineering class (AASHTO) of the soil 50 cm down under most of the strip, e.g. "A-6"
soil_subgrade         "good" (sand, gravel), "fair" (silt) or "poor" (clay) as the base under a strip
roads_crossing        kinds of mapped road crossing the strip, in OpenStreetMap's words (track, primary, ...)
road_check            "road crosses" if a road on OpenStreetMap crosses the strip, else "no mapped road"
                      (farm tracks are often unmapped, so that doesn't promise there's no road)
land_managers         who manages the public or protected land under the strip (USGS PAD-US), if any
land_check            "private" if PAD-US lists none, else the kind of manager: "state", "federal", ...
airspace_notes        the airports within 8 km and the airspace reaching the ground that the strip is under
airspace_check        "clear", or "near an airport", "controlled airspace", "special use airspace" (FAA data)
flood_check           "outside" FEMA's 1%-a-year flood zone, "in flood zone AE" (its zones), "not studied"
                      (FEMA zone D) or "not mapped" (no FEMA map there)
wetlands              kinds of wetland on the National Wetlands Inventory the strip touches, or "none mapped"
                      (the map includes stock ponds and ditches, so a person should look)
"""

# Giving the model the known limits up front means its "What this screen cannot tell us" section
# repeats real limits instead of inventing its own.
LIMITATIONS = """\
- Elevation is the 30 m Copernicus GLO-30 surface model (includes buildings and trees), smoothed over 90 m;
  too coarse for engineering. The ground_check column re-measures each site with finer bare-earth data.
- Land cover is ESA WorldCover 2021 at 10 m, resampled to 30 m; narrow roads are often missed.
- The search avoided soil that floods, and soil_check looked again with newer data. Both use USDA's soil
  survey, whose lines can be tens of meters off. soil_strength is USDA's rating for unpaved roads, the
  closest it has to bearing strength, but it's no substitute for testing the ground.
- Roads come from OpenStreetMap (road_check), which misses many farm tracks. Fences, gullies and buildings
  aren't checked at all: the aerial photo is the only way to see them.
- The approach check covers turbines, power lines mapped on OpenStreetMap (most heights assumed) and
  obstacles the FAA lists. Unmapped lines and short obstacles the FAA doesn't list are missed.
- land_check says who manages public land; it can't name private owners (that needs county records).
- airspace_check looks for airports within 8 km and airspace reaching the ground; it isn't an FAA
  airspace review, which every new airstrip needs (FAA Form 7480-1).
- flood_check and wetlands come from FEMA's and Fish and Wildlife's maps; many rural counties have no
  FEMA map, and a mapped wetland needs a person to confirm it.
- Runway orientation was chosen for flatness, not for prevailing winds.
- The approach-surface dimensions are approximate, not the exact FAA Part 77 values.
- The earthwork figure is a rough comparison between sites, not a design or a cost.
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


def load_inputs(folder=None):
    """
    Read the sites table, plus the run settings and your notes if those files exist: from `folder`, or
    from the current place's own files.
    """
    folder = folder or place.FOLDER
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
    "wind_coverage_pct": ("wind coverage at a 20 knot crosswind limit", "least covered", "best covered"),
    "ground_earthwork_m3": ("earthwork to grade the strip (rough estimate)", "least earthwork",
                            "most earthwork"),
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
    return "\n".join(lines + check_facts(df) + site_checks(df))


# The verdict columns, in the words site_checks uses for them.
VERDICTS = {"ground_check": "ground", "soil_check": "soil", "soil_strength": "soil strength",
            "soil_subgrade": "subgrade", "road_check": "road",
            "land_check": "land", "airspace_check": "airspace", "flood_check": "FEMA flood", "wetlands": "wetlands"}


def site_checks(df):
    """
    Every check's verdict for each site, one line per site. With 8 checks across 30 columns the LLM
    mixed up sites (it gave one site's soil to another), so it is handed each site's line instead.
    """
    present = [c for c in VERDICTS if c in df.columns]
    if not present:
        return []
    return ["- each site's check results (copy these words; don't read them across the table):"] + [
        f"  rank {row['rank']}: " + "; ".join(f"{VERDICTS[c]}: {row[c]}" for c in present) for _, row in df.iterrows()]


def check_facts(df):
    """
    Which sites the ground, soil and road checks flag, and which pass both, counted by the code: the LLM once
    listed three ranks and called them six sites. Checks that haven't run are left out.
    """
    def group(rows):
        return f"{len(rows)} of {len(df)}" + (f" (ranks {', '.join(map(str, rows['rank']))})" if len(rows) else "")
    facts = []
    if "ground_check" in df.columns:
        facts.append(f"- sites the ground check flags as rough: {group(df[df['ground_check'] == 'rough'])}.")
    if "soil_check" in df.columns:
        facts += [f"- sites on soil that floods or ponds (wet): {group(df[df['soil_check'] == 'wet'])}.",
                  f"- sites with too much unsurveyed soil to say: {group(df[df['soil_check'] == 'unsurveyed'])}."]
    if "ground_check" in df.columns and "soil_check" in df.columns:
        good = df[(df["ground_check"] == "flat") & (df["soil_check"] == "dry")]
        facts.append(f"- sites that pass BOTH checks (flat and dry): {group(good)}.")
    if "soil_strength" in df.columns:
        facts.append(f"- sites on weak soil (very limited for unpaved roads): {group(df[df['soil_strength'] == 'weak'])}.")
    if "soil_subgrade" in df.columns:
        facts.append(f"- sites on a clay subgrade (poor base): {group(df[df['soil_subgrade'] == 'poor'])}.")
    if "road_check" in df.columns:
        facts.append(f"- sites with a mapped road across the strip: {group(df[df['road_check'] == 'road crosses'])}.")
    if "land_check" in df.columns:
        facts.append(f"- sites on public or protected land (not private): {group(df[df['land_check'] != 'private'])}.")
    if "airspace_check" in df.columns:
        facts.append(f"- sites near an airport or under airspace: {group(df[df['airspace_check'] != 'clear'])}.")
    if "flood_check" in df.columns:
        in_zone = df["flood_check"].fillna("").str.startswith("in flood zone")
        facts.append(f"- sites in FEMA's 1% flood zone: {group(df[in_zone])}.")
    if "wetlands" in df.columns:
        facts.append(f"- sites touching a mapped wetland: {group(df[df['wetlands'] != 'none mapped'])}.")
    return facts


def section_instruction(heading, what):
    return (f"\nWrite ONLY this one section of the report, in Markdown. Start with exactly this heading:\n"
            f"## {heading}\nLength: {what}.\n")


def build_messages(df, settings, notes, section=SECTIONS[0], checked_claims=""):
    """
    Build the two messages sent to the model: the system message (rules) and one user message
    holding everything it needs: the table, what each column means, the settings, the known
    limits, and your notes. `checked_claims` (from claims.py) are comparisons the code has verified.
    """
    # Only the columns the report needs. x, y and angle_deg are left out because they're internal
    # numbers that would only distract the model.
    cols = ["rank", "approx_runway", "true_heading_deg", "mean_slope_pct", "end_to_end_grade_pct",
            "elevation_m", "nearest_turbine_m", "part77_penetrations", "wind_coverage_pct",
            "ground_p95_slope_pct", "ground_earthwork_m3",
            "ground_check", "soil_main", "soil_wet_pct", "soil_unsurveyed_pct", "soil_check",
            "soil_weak_pct", "soil_strength", "soil_aashto", "soil_subgrade", "roads_crossing", "road_check", "land_managers", "land_check",
            "airspace_notes", "airspace_check", "flood_check", "wetlands", "lat", "lon"]
    # lat/lon rounded to 5 decimals (about 1 m): precise enough, with fewer digits to copy wrongly.
    table = df[[c for c in cols if c in df.columns]].round({"lat": 5, "lon": 5}).to_csv(index=False)
    user = (f"Ranked candidate sites (CSV):\n{table}\n"
            f"Column meanings:\n{DATA_DICTIONARY}\n"
            f"Facts computed by the code (use these for every most/least and higher/lower claim):\n"
            f"{ranking_facts(df)}\n\n"
            + (f"Checked claims (the code verified each one; every most/least, higher/lower or range "
               f"statement you make must be one of these):\n{checked_claims}\n\n" if checked_claims else "")
            + f"Settings and summary for this run (JSON):\n{json.dumps(settings, indent=2)}\n\n"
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
# whole and not as a fragment of a longer token. A comma counts as a thousands separator only before
# exactly three digits, so an order written "ranks 14,10,9" is three ranks, not the number 14,109.
NUM_RE = re.compile(r"(?<![\w.])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


# "over 9,500 m" for 9,588 m is fair: a round number that says it's rounded may be this far off.
HEDGE_RE = re.compile(r"\b(over|above|more than|under|below|less than|nearly|almost|about|around|roughly|"
                      r"approximately)\s+$", re.I)
OVER_WORDS, UNDER_WORDS = ("over", "above", "more than"), ("under", "below", "less than", "nearly", "almost")
ROUNDED_WITHIN = 0.02


def is_fair_rounding(raw, before, allowed):
    """True for a round number like "over 9,500" that sits just beside a real value, on the side it says."""
    hedge = HEDGE_RE.search(before)
    if not hedge or not raw.endswith("0") or "." in raw:
        return False
    word, n = hedge.group(1).lower(), float(raw)
    low = n if word in OVER_WORDS else n * (1 - ROUNDED_WITHIN)
    high = n if word in UNDER_WORDS else n * (1 + ROUNDED_WITHIN)
    return any(low <= value <= high for value in allowed)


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
    # 10 km, the land-cover year, Part 77, UTM zone 13, the 34:1 slope, 3,048 m ramp, number of sites,
    # and 95 (the "p95" slope is the 95th percentile; REQ-010 asks for 95% wind coverage)
    vals.update([w.STRIP_LENGTH_M, 6000, w.STRIP_WIDTH_M, w.RES_M, 10, 2021, 77, 13, w.APPROACH_SLOPE,
                 w.APPROACH_LEN_M, len(df), 95])
    vals |= {v / 1000 for v in vals}            # meters -> kilometers
    return vals


def plain(text):
    """
    The text with the typography LLMs like swapped for plain characters: a non-breaking hyphen
    ("second-smallest") becomes "-", and a narrow space between digits ("9 648 m") becomes a comma.
    Without this, a bigger model's report hid a wrong claim from both checks.
    """
    text = text.translate({0x2010: "-", 0x2011: "-", 0x2012: "-"})
    return re.sub(r"(?<=\d)[   ](?=\d{3}\b)", ",", text)


def unverified_numbers(text, allowed):
    """
    Find the numbers in the report that don't match any allowed number.
    Returns a list of (number, surrounding text) pairs, so a person can see where each one appeared.

    How close counts as a match depends on how the report wrote the number:
      "0.5"   (1 decimal)   matches anything from 0.45 to 0.55, so a rounded 0.501 passes
      "2,970" (no decimals) matches 2969.5 to 2970.5
      "over 9,500" (round, and says so) matches a value up to 2% above it
    """
    text = plain(text)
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
        exact = any(abs(n - a) <= max(tol, 1e-6 * abs(a)) for a in allowed)
        if not exact and not is_fair_rounding(raw, text[:m.start()], allowed):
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
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")

# A claim can be limited to a group: "within the top five", "among ranks 1-5". The range and most/least
# checks then judge it within that group. A group the code can't pin down ("all other sites", "among
# those") means the claim is skipped, rather than judged against the wrong sites. (Before this, scoped
# claims were judged against all 15 sites: an eval found half the flags on scoped prose were false.)
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10}
GROUP_SIZE = r"(\d+|" + "|".join(NUMBER_WORDS) + r")"
# "top five", "top 5", or "the five highest-ranked sites"
TOP_N_RE = re.compile(rf"\btop {GROUP_SIZE}\b|\b{GROUP_SIZE} (?:highest|top|best)[- ]ranked\b", re.I)
# The end must be a rank: "from rank 14 to 9,961 m" isn't ranks 14 to 9.
RANK_SPAN_RE = re.compile(r"\branks? (\d+)\s*(?:-|–|to|through)\s*(\d+)\b(?![.,]\d|\s?(?:%|km|m)(?![a-z]))", re.I)
# "across the five" points back to a group named earlier, which the code can't see, so it's vague too.
VAGUE_SCOPE_RE = re.compile(r"\b(among|within|all other|other sites|of these|of those|the rest|"
                            r"top-ranked|their|these|those|the (?:" + "|".join(NUMBER_WORDS) + r"))\b", re.I)
# "second-smallest", "3rd closest": the place in the order a claim names (a bare "smallest" is 1st).
ORDINAL_WORDS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
                 "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth"]
ORDINALS = {word: place for place, word in enumerate(ORDINAL_WORDS, start=1)}
SUFFIXES = {1: "st", 2: "nd", 3: "rd"}                                   # 1st, 2nd, 3rd, then 4th...15th
ORDINALS.update({f"{n}{SUFFIXES.get(n, 'th')}": n for n in range(1, 16)})


def scope(text, df):
    """The sites a claim is about: all of df, the group the text names, or None if the group is vague."""
    span = RANK_SPAN_RE.search(text)
    if span:
        return df[df["rank"].between(int(span.group(1)), int(span.group(2)))]
    top = TOP_N_RE.search(text)
    if top:
        n = (top.group(1) or top.group(2)).lower()
        return df[df["rank"] <= (int(n) if n.isdigit() else NUMBER_WORDS[n])]
    return None if VAGUE_SCOPE_RE.search(text) else df


def same_value(raw, value):
    """True if a number as written ("0.5", "2,970") matches a data value, allowing for its rounding."""
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    return abs(float(raw.replace(",", "")) - value) <= 0.5 * 10 ** (-decimals) + 1e-9


def wrong_range(text, df, where=""):
    """Ranges like 'from A to B' where A and B are one column's values but not its lowest and highest."""
    bad = []
    for m in RANGE_RE.finditer(text):
        a, b = m.group(1), m.group(3)
        for col in RANKED_COLUMNS:
            values = df[col].dropna() if col in df.columns else []
            both_in_column = any(same_value(a, v) for v in values) and any(same_value(b, v) for v in values)
            if both_in_column and not (same_value(a, values.min()) and same_value(b, values.max())):
                real = f"{values.min():g} to {values.max():g}"
                bad.append((m.group(), f"the real range of {col}{where} is {real}"))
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


def wrong_extremes(clause, df, where=""):
    """
    Claims like 'the most distant turbine (9,648 m)' where the value isn't that column's extreme.
    A value found in several columns only counts as wrong if it's the extreme of none of them.
    """
    bad = []
    for m in EXTREME_RE.finditer(clause):
        word, raw = m.group(1).lower(), m.group(2)
        # "ordered from smallest to largest are ranks 3 (0.024%), ..." reads out an order, it
        # doesn't call rank 3 the largest. (That wording comes from the facts the code hands over.)
        reads_out_an_order = re.search(r"\bto\s*$", clause[:m.start()], re.I)
        if reads_out_an_order:
            continue
        # "the second-smallest grade (0.19%)" claims 2nd place, not 1st: check that place instead.
        before = re.search(r"(\w+)[\s-]*$", clause[:m.start()])
        place = ORDINALS.get(before.group(1).lower(), 1) if before else 1
        ends = []          # the value at that place, for each column holding the claimed value
        for col in RANKED_COLUMNS:
            values = df[col].dropna() if col in df.columns else []
            if any(same_value(raw, v) for v in values) and place <= len(values):
                in_order = sorted(values, reverse=word in HIGHEST_WORDS)
                ends.append((col, in_order[place - 1]))
        if ends and not any(same_value(raw, end) for _, end in ends):
            col, end = ends[0]
            claim = word if place == 1 else f"{before.group(1).lower()}-{word}"
            bad.append((m.group(), f"the {claim} {col}{where} is {end:g}"))
    return bad


COLUMN_NAME_SHARE_RE = re.compile(r"\b(roughest|steepest)[\s-]+5\s?%", re.I)


def wrong_comparisons(text, df):
    """
    Every wrong range, extreme, backwards comparison, count and "all sites" claim in the report, as
    (part, why) pairs. Each claim
    is judged within the group named earlier in its sentence or in its own clause: "Among ranks 1-5,
    rank 1 has the highest grade" is judged within ranks 1-5.
    """
    bad = []
    # "the roughest 5% of the ground (0.98%)" names a column: its 5% isn't a value, its "roughest" isn't
    # a claim that this site is the roughest
    text = COLUMN_NAME_SHARE_RE.sub("rough-share", plain(text))
    for sentence in SENTENCE_RE.split(text):
        so_far = ""
        for clause in CLAUSE_RE.split(sentence):
            so_far += clause + " "
            group = scope(so_far, df)
            if group is not None and len(group):
                where = "" if group is df else f" among ranks {group['rank'].min()}-{group['rank'].max()}"
                bad += wrong_range(clause, group, where) + wrong_extremes(clause, group, where)
            if backwards_comparison(clause):
                bad.append((clause.strip(), "the numbers say the opposite"))
        bad += group_claims.wrong_claims(sentence, df, lambda part: scope(part, df))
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
        check += ("No range, higher/lower comparison, count, \"all sites\" claim or flat/rough/dry/wet "
                  "verdict in this report contradicts the data.")
    return check, len(bad), len(wrong)


def write_sections(df, settings, notes, chat=llm.chat, checked_claims=""):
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
        messages = build_messages(df, settings, notes, section, checked_claims)
        text = chat(messages, temperature=0.2).strip()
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
    with_claims = "--claims" in sys.argv          # see claims.py: comparisons stated as data first
    if with_claims:
        import claims
        report, claim_results = claims.write_report(df, settings, notes)
    else:
        report = write_sections(df, settings, notes)

    # The report is saved even when a check fails: the checks FLAG problems for a person to review,
    # they don't block the report.
    check, n_bad, n_wrong = check_sections(report, df, settings, notes)
    if with_claims:
        check += claims.claims_section(claim_results)
    with open(place.path("site_report.md"), "w", encoding="utf-8") as f:
        f.write(f"# WindRunner airstrip screen near {place.NAME}: site report\n\n" + report + check + "\n")
    print(f"Saved site_report.md - {n_bad} unverified number(s), {n_wrong} wrong comparison(s)")


if __name__ == "__main__":
    main()
