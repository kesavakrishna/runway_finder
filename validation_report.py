"""
Writes validation_report.md from the results of validate.py. It only formats numbers that were
already computed; nothing is measured here.
"""

import windrunner_strip_finder as w
from ground_check import RUNWAY_YARDSTICK, as_flat_as_runways
from validate import NEARBY_M, OPTIONS, yardstick

LABELS = {"before": "Before (every square <= 1.5%)", "after": "After (smoothed, 5% may be rough)"}


def table(header, rows):
    """A markdown table from a header list and a list of row lists."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]


def share(hits, total):
    return f"{hits}/{total} ({hits / total:.0%})" if total else "-"


def write(results, picks, ruler, held_out=(), path="validation_report.md"):
    tested = [r for r in results if r["tested"]]
    held_tested = [r for r in held_out if r["tested"]]
    lines = (["# Validation: the screen against the real world", ""]
             + check1_section(tested)
             + held_out_section(held_tested, ruler)
             + check2_section(picks, ruler)
             + runways_section(tested)
             + runways_section(held_tested, "Every held-out runway tested")
             + left_out_section([r for r in results + list(held_out) if not r["tested"]]))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def write_place(results, farthest_km, path):
    """The report for a place other than Limon: check 1 on its nearest runways."""
    tested = [r for r in results if r["tested"]]
    here = yardstick(tested)
    lines = (["# Validation: can the flatness rule be trusted here?", "",
              "The rule was tuned on the Colorado plains. This is the same test on the real runways nearest "
              f"to this place (up to {farthest_km} km away).", "",
              "**Read the last row first.** Many real runways are steeper than the WindRunner's limit, and "
              "the screen is right to reject those. The last row keeps only the ones that meet the limit: a low "
              "score there means the screen misses good ground.",
              ""]
             + check1_table(tested)
             + ["", "Paved runways are mapped as built-up, so the terrain-only row is the fairest test.", "",
                f"Measured with 3DEP bare earth ({here['n']} with data), the typical runway here has a "
                f"median square of {here['median_slope_pct']}% and roughest 5% of {here['p95_slope_pct']}%. "
                f"The ground check calls a site flat up to {RUNWAY_YARDSTICK['median_slope_pct']}% and "
                f"{RUNWAY_YARDSTICK['p95_slope_pct']}%, from the Colorado runways.", ""]
             + runways_section(tested)
             + left_out_section([r for r in results if not r["tested"]]))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def meets_rule(r):
    """
    True if the runway's ground meets the flatness rule on accurate bare-earth data. The rule allows 5% of
    squares over the slope limit, which is the same as the 95th percentile being within the limit.
    """
    return bool(r["flatness"]) and r["flatness"]["p95_slope_pct"] <= w.MAX_SLOPE_PCT


def check1_table(tested):
    unpaved = [r for r in tested if r["group"] == "unpaved"]
    paved = [r for r in tested if r["group"] == "paved"]
    groups = [("All runways, all rules", tested, "found"),
              ("Unpaved (turf, dirt, gravel), all rules", unpaved, "found"),
              ("Paved, all rules", paved, "found"),
              ("All runways, terrain only (land cover ignored)", tested, "terrain_ok"),
              ("Only runways that meet the rule on bare-earth data, terrain only",
               [r for r in tested if meets_rule(r)], "terrain_ok")]
    rows = [[label] + [share(sum(r["options"][o][key] for r in group), len(group)) for o in OPTIONS]
            for label, group, key in groups]
    return table(["Runways accepted"] + [LABELS[o] for o in OPTIONS], rows)


def check1_section(tested):
    return ["## Check 1: does the screen accept real runways?", "",
            f"Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own "
            f"rules: would it fit a strip of the same length and direction within {NEARBY_M} m of it?", ""
            ] + check1_table(tested) + [
            "", "Paved runways are mapped as built-up, and the screen is right to keep new strips off built "
            "land, so the terrain-only row is the fairest test of the flatness rule.", ""]


def held_out_section(held, ruler):
    """Check 1 again on runways the fix was never tuned on, and their flatness against the yardstick."""
    if not held:
        return []
    theirs = yardstick(held)
    return (["## Check 1 again, on held-out runways", "",
             "The fix above was chosen by looking at the Colorado runways, so its score there is a little "
             "optimistic. These runways, on the same high plains in western Kansas and Nebraska, played no "
             "part in choosing it. Nothing was changed after seeing them.", ""]
            + check1_table(held)
            + ["", f"Measured with 3DEP bare earth ({theirs['n']} with data), the typical held-out runway "
               f"has a median square of {theirs['median_slope_pct']}% and roughest 5% of "
               f"{theirs['p95_slope_pct']}%, against {ruler['median_slope_pct']}% and "
               f"{ruler['p95_slope_pct']}% for the Colorado yardstick.", ""])


def pick_summary(rows, ruler):
    measured = [p for p in rows if p["flatness"]]
    passed = sum(as_flat_as_runways(p["flatness"], ruler) for p in measured)
    worst = max((p["flatness"]["p95_slope_pct"] for p in measured), default="-")
    return [len(rows), share(passed, len(measured)), worst]


def yardstick_drift(ruler):
    """A warning if ground_check.py's copy of the yardstick no longer matches today's measurement."""
    drifted = [k for k, v in RUNWAY_YARDSTICK.items() if abs(v - ruler[k]) > 0.01]
    if not drifted:
        return []
    return [f"**Warning:** RUNWAY_YARDSTICK in ground_check.py is out of date ({', '.join(drifted)}). "
            f"Update it to {ruler['median_slope_pct']} / {ruler['p95_slope_pct']} so the ground check "
            "judges sites by today's measurement.", ""]


def check2_section(picks, ruler):
    summary = [[LABELS[o]] + pick_summary(picks[o], ruler) for o in OPTIONS]
    detail = []
    for p in picks["after"]:
        f = p["flatness"]
        verdict = "no data" if not f else ("yes" if as_flat_as_runways(f, ruler) else "**no**")
        numbers = [f["median_slope_pct"], f["p95_slope_pct"], f["end_to_end_pct"]] if f else ["-"] * 3
        detail.append([p["rank"], p["screen_end_to_end_pct"]] + numbers + [verdict])
    return (["## Check 2: are the screen's picks really flat?", "",
             "Every pick is measured again with USGS 3DEP bare-earth elevation (10 m, averaged to 30 m). "
             "The yardstick is the typical real runway, measured the same way "
             f"({ruler['n']} runways with data): median square {ruler['median_slope_pct']}%, "
             f"roughest 5% of squares {ruler['p95_slope_pct']}%, end to end {ruler['end_to_end_pct']}%. "
             "A pick passes if its typical and roughest squares are no worse than that.", ""]
            + yardstick_drift(ruler)
            + table(["Rule", "Sites picked", "As flat as a real runway",
                     "Roughest 5% of squares, worst pick %"], summary)
            + ["", "Every pick under the new rule:", ""]
            + table(["Rank", "Screen's end-to-end %", "3DEP median square %", "3DEP roughest 5% %",
                     "3DEP end-to-end %", "As flat as a real runway"], detail)
            + [""])


def runways_section(tested, title="Every runway tested"):
    rows = []
    for r in sorted(tested, key=lambda r: (r["options"]["after"]["found"], r["airport"])):
        yes_no = ["yes" if r["options"][o]["found"] else "no" for o in OPTIONS]
        bare = r["flatness"]["median_slope_pct"] if r["flatness"] else "-"
        rows.append([f"{r['airport']} {r['name']}", r["runway"], r["surface"], r["length_m"]] + yes_no
                    + [bare, r["options"]["after"]["why"] or "-"])
    if not tested:
        return []
    return ([f"## {title}", ""]
            + table(["Airport", "Runway", "Surface", "Length m", "Before", "After", "3DEP median square %",
                     "Why rejected (after)"], rows)
            + [""])


def left_out_section(left_out):
    lines = [f"## Left out ({len(left_out)}): end coordinates disagree with the listed length", ""]
    return lines + ([f"- {r['airport']} {r['runway']}: listed {r['length_m']} m, ends are "
                     f"{r['measured_m']} m apart" for r in left_out] or ["None."])
