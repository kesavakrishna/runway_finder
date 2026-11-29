"""
Writes validation_report.md from the results of validate.py. It only formats numbers that were
already computed; nothing is measured here.
"""

from ground_check import RUNWAY_YARDSTICK, as_flat_as_runways
from validate import NEARBY_M, OPTIONS

LABELS = {"before": "Before (every square <= 1.5%)", "after": "After (smoothed, 5% may be rough)"}


def table(header, rows):
    """A markdown table from a header list and a list of row lists."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]


def share(hits, total):
    return f"{hits}/{total} ({hits / total:.0%})" if total else "-"


def write(results, picks, ruler, path="validation_report.md"):
    tested = [r for r in results if r["tested"]]
    lines = (["# Validation: the screen against the real world", ""]
             + check1_section(tested)
             + check2_section(picks, ruler)
             + runways_section(tested)
             + left_out_section([r for r in results if not r["tested"]]))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def check1_section(tested):
    unpaved = [r for r in tested if r["group"] == "unpaved"]
    paved = [r for r in tested if r["group"] == "paved"]
    groups = [("All runways, all rules", tested, "found"),
              ("Unpaved (turf, dirt, gravel), all rules", unpaved, "found"),
              ("Paved, all rules", paved, "found"),
              ("All runways, terrain only (land cover ignored)", tested, "terrain_ok")]
    rows = [[label] + [share(sum(r["options"][o][key] for r in group), len(group)) for o in OPTIONS]
            for label, group, key in groups]
    return ["## Check 1: does the screen accept real runways?", "",
            f"Each real runway on the eastern Colorado plains (OurAirports) is checked with the screen's own "
            f"rules: would it fit a strip of the same length and direction within {NEARBY_M} m of it?", ""
            ] + table(["Runways accepted"] + [LABELS[o] for o in OPTIONS], rows) + [
            "", "Paved runways are mapped as built-up, and the screen is right to keep new strips off built "
            "land, so the terrain-only row is the fairest test of the flatness rule.", ""]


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


def runways_section(tested):
    rows = []
    for r in sorted(tested, key=lambda r: (r["options"]["after"]["found"], r["airport"])):
        yes_no = ["yes" if r["options"][o]["found"] else "no" for o in OPTIONS]
        bare = r["flatness"]["median_slope_pct"] if r["flatness"] else "-"
        rows.append([f"{r['airport']} {r['name']}", r["runway"], r["surface"], r["length_m"]] + yes_no
                    + [bare, r["options"]["after"]["why"] or "-"])
    return (["## Every runway tested", ""]
            + table(["Airport", "Runway", "Surface", "Length m", "Before", "After", "3DEP median square %",
                     "Why rejected (after)"], rows)
            + [""])


def left_out_section(left_out):
    lines = [f"## Left out ({len(left_out)}): end coordinates disagree with the listed length", ""]
    return lines + ([f"- {r['airport']} {r['runway']}: listed {r['length_m']} m, ends are "
                     f"{r['measured_m']} m apart" for r in left_out] or ["None."])
