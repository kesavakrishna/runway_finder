"""
Validation: check the screen against the real world.
(Run after windrunner_strip_finder.py. It doesn't need the LLM.)

Both checks run twice: with the screen's original strict flatness rule ("before") and with the
fix this validation led to ("after": smoothed heights, and 5% of squares allowed to be rough).

CHECK 1: DOES THE SCREEN ACCEPT REAL RUNWAYS?  (is it too strict?)
  A real airstrip on the eastern Colorado plains is a place someone already judged flat and open
  enough for a runway, so the screen's rules should accept it. For each real runway whose two ends
  are known (from OurAirports, a free, volunteer-maintained airport database), we load the same
  30 m elevation and land-cover data around it and apply the screen's own rules. The question:
  would the screen fit a strip of that length, pointing the same way, within 150 m of where the
  runway really is? A "no" means the screen is stricter than reality, and the report says why.
  "Terrain only" repeats it with land cover ignored, because paved runways are rightly mapped as
  built-up, and the screen is right to keep new strips off built land.

CHECK 2: ARE THE SCREEN'S PICKS REALLY FLAT?  (is it too loose?)
  Loosening the rule could let rough ground through, so each site the screen picks is measured
  again with different elevation data: USGS 3DEP bare earth (10 m, averaged to 30 m squares).
  Copernicus, which the screen uses, measures the top of buildings and crops; 3DEP measures the
  ground. The yardstick is the real runways, measured the same way: a pick passes if the ground
  under it is at least as flat as under a typical real runway.

ANOTHER PLACE (run_all.py --place)
  The flatness rule was tuned on the Colorado plains, so each new place gets its own check 1, on the
  NEARBY_RUNWAYS real runways closest to it. The rule itself never changes from place to place: the
  aircraft needs the same ground everywhere. The check says how far to trust the rule there.

LIMITS
  - It's a small sample (a few dozen runways), and OurAirports' coordinates can be off. Runways
    whose end coordinates disagree with their listed length are left out of the score and listed.
  - The fix was chosen by looking at these same runways, so check 1's "after" score is a little
    optimistic. So check 1 is repeated on a held-out set it never saw (western Kansas and
    Nebraska). Check 2 is the guard against having loosened too far.
  - 3DEP's 10 m data doesn't cover every runway; those are left out of the yardstick.
  - The turbine and approach rules aren't tested here: real airports weren't built near turbines.

Outputs: validation_report.md, validation_runways.csv, validation_heldout.csv, validation_picks.csv
         (downloads are cached in validation_cache/)
Run:
  python validate.py
"""

import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import place
import windrunner_strip_finder as w
from ground_check import chip_bbox, flatness, footprint_mask, grid_angle, load_3dep_chip, site_flatness

OURAIRPORTS_URL = "https://davidmegginson.github.io/ourairports-data/"
CACHE_DIR = "validation_cache"      # in the place's folder, because the ground is saved in its projection
REGION = "US-CO"
WEST_EDGE_LON = -104.3      # east of here is the high plains: the same kind of land as the study area
# A held-out set the fix was never tuned on: the same high plains, in the next states east. West of
# 101 W, so the screen's map projection (UTM zone 13) still measures lengths to within 0.2%.
HELD_OUT_REGIONS = ("US-KS", "US-NE")
HELD_OUT_EAST_EDGE_LON = -101.0
NEARBY_RUNWAYS = 40         # for another place: how many of the closest real runways to test
MAX_DEGREES_EAST_WEST = 3.5   # ...but none so far east or west that the map projection distorts lengths
DOWNLOADS_AT_ONCE = 4
SKIP_TYPES = ("heliport", "closed", "seaplane_base", "balloonport")
FT_TO_M = 0.3048
MIN_RUNWAY_M = 450          # shorter strips are only a few 30 m squares long, too few to test fairly
LENGTH_MISMATCH = 0.25      # leave out runways whose ends are >25% off their listed length (bad coordinates)
NEARBY_M = 150              # the screen "finds" a runway if a strip fits within this distance of its center
CHIP_MARGIN_M = 1000        # ground loaded around each runway beyond its ends (> the screen's edge band)

# The two flatness rules being compared. Both are spelled out, so the report always shows the
# same before/after, whatever the screen's defaults are.
OPTIONS = {
    "before": {"smooth_squares": 1, "allow_rough_pct": 0.0},    # every square <= 1.5%
    "after": {"smooth_squares": 3, "allow_rough_pct": 5.0},     # smoothed, 5% may be rough
}

# ESA WorldCover land-cover codes, in words, for the report.
LANDCOVER_NAMES = {10: "trees", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built-up",
                   60: "bare", 70: "snow/ice", 80: "water", 90: "wetland", 95: "mangroves",
                   100: "moss/lichen"}
PAVED_PREFIXES = ("ASP", "CON", "BIT", "PEM", "PAV")
GRASSLAND = 30


# ============================================================================= THE REAL RUNWAYS
def cached_download(name):
    """Path to one OurAirports CSV, downloaded the first time and reused after that."""
    path = os.path.join(place.SHARED_CACHE, name)
    if not os.path.exists(path):
        import requests
        os.makedirs(place.SHARED_CACHE, exist_ok=True)
        r = requests.get(OURAIRPORTS_URL + name, timeout=w.API_TIMEOUT_S)
        r.raise_for_status()
        with open(path, "wb") as f:
            f.write(r.content)
    return path


def load_runways(regions=(REGION,), west_edge=WEST_EDGE_LON, east_edge=180.0):
    """Usable runways in `regions` between the two longitudes.
    The defaults are the eastern Colorado plains, the set the fix was tuned on."""
    import pandas as pd
    airports = pd.read_csv(cached_download("airports.csv"), low_memory=False)
    in_region = airports.iso_region.isin(regions) & airports.longitude_deg.between(west_edge, east_edge)
    return usable_runways(airports[in_region])


def nearest_runways(lat, lon, how_many=NEARBY_RUNWAYS):
    """The usable US runways closest to a place, nearest first."""
    import pandas as pd
    airports = pd.read_csv(cached_download("airports.csv"), low_memory=False)
    near = (airports.longitude_deg - lon).abs() <= MAX_DEGREES_EAST_WEST
    df = usable_runways(airports[near & (airports.iso_country == "US")])
    north = df.le_latitude_deg - lat
    east = (df.le_longitude_deg - lon) * np.cos(np.radians(lat))
    return df.assign(km_away=np.hypot(north, east) * place.KM_PER_DEGREE).nsmallest(how_many, "km_away")


def usable_runways(airports):
    """Open runways at these airports, with both end coordinates known and long enough to test."""
    import pandas as pd
    runways = pd.read_csv(cached_download("runways.csv"), low_memory=False)
    airports = airports[~airports.type.isin(SKIP_TYPES)]
    df = runways.merge(airports[["ident", "name"]], left_on="airport_ident", right_on="ident")
    ends = ["le_latitude_deg", "le_longitude_deg", "he_latitude_deg", "he_longitude_deg"]
    long_enough = df.length_ft * FT_TO_M >= MIN_RUNWAY_M
    df = df[(df.closed == 0) & df[ends].notna().all(axis=1) & long_enough]
    return df.reset_index(drop=True)


def surface_group(surface):
    """'paved' or 'unpaved' (turf, dirt, gravel...). The unpaved ones are most like WindRunner's strip."""
    if not isinstance(surface, str):
        return "unknown"
    return "paved" if surface.upper().startswith(PAVED_PREFIXES) else "unpaved"


def runway_geometry(row, to_utm):
    """
    Center (UTM meters), direction arrow u (1 m long, map east/north), and length measured
    from the two end coordinates.
    """
    x1, y1 = to_utm.transform(row.le_longitude_deg, row.le_latitude_deg)
    x2, y2 = to_utm.transform(row.he_longitude_deg, row.he_latitude_deg)
    along = np.array([x2 - x1, y2 - y1])
    measured = float(np.hypot(*along))
    return (x1 + x2) / 2, (y1 + y2) / 2, along / measured, measured


# ============================================================================= DOWNLOADS
def load_chip(name, cx, cy, half_m, to_lonlat):
    """The screen's own data (Copernicus elevation, WorldCover) around (cx, cy), cached."""
    path = os.path.join(place.path(CACHE_DIR), f"chip_{name}.npz")
    if os.path.exists(path):
        z = np.load(path)
        return z["dem"], z["landcover"], z["xs"], z["ys"]
    dem, landcover, xs, ys = w.load_layers(bbox=chip_bbox(cx, cy, half_m, to_lonlat))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path, dem=dem, landcover=landcover, xs=xs, ys=ys)
    return dem, landcover, xs, ys


# ============================================================================= CHECK 1: SCORING ONE RUNWAY
def score_runway(dem, landcover, xs, ys, cx, cy, u, length_m, settings=None):
    """
    Apply the screen's rules (with `settings`, default: the screen's defaults) to one real runway.
    Returns a dict:
      found         the screen fits a strip this long, this direction, within NEARBY_M of the center
      max_slope_pct the steepest square under the real runway
      steep_share   share of squares under it steeper than the screen's limit
      bad_cover     share of squares under it with unbuildable land cover, and the most common one
    """
    s = {**w.DEFAULT_SETTINGS, **(settings or {}), "strip_length_m": length_m}
    _, fits, _, _ = w.strip_grids(dem, landcover, s, angles=[grid_angle(u)])
    slope = w.slope_percent(dem, smooth_squares=s["smooth_squares"])
    gx, gy = np.meshgrid(xs - cx, ys - cy)
    near_center = np.hypot(gx, gy) <= NEARBY_M
    under = footprint_mask(xs, ys, cx, cy, u, length_m)
    bad_cover = under & ~np.isin(landcover, w.SUITABLE_LANDCOVER)
    worst_cover = ""
    if bad_cover.any():
        codes, counts = np.unique(landcover[bad_cover], return_counts=True)
        worst_cover = LANDCOVER_NAMES.get(int(codes[np.argmax(counts)]), "unknown")
    return {"found": bool((fits & near_center).any()),
            "max_slope_pct": round(float(np.nanmax(slope[under])), 2),
            "steep_share": round(float((slope[under] > s["max_slope_pct"]).mean()), 3),
            "allowed_share": s["allow_rough_pct"] / 100,
            "bad_cover_share": round(float(bad_cover.sum() / under.sum()), 3),
            "worst_cover": worst_cover}


def why_rejected(score):
    """Plain-English reasons the screen rejected a real runway ('' if it was accepted)."""
    if score["found"]:
        return ""
    reasons = []
    if score["steep_share"] > score.get("allowed_share", 0):
        reasons.append(f"too steep ({score['steep_share']:.0%} of squares over {w.MAX_SLOPE_PCT:g}%, "
                       f"steepest {score['max_slope_pct']:g}%)")
    if score["bad_cover_share"] > 0:
        reasons.append(f"land cover ({score['bad_cover_share']:.0%} {score['worst_cover']})")
    return "; ".join(reasons) or "fits only off-center (position or pixel edge effects)"


def score_all_options(dem, landcover, xs, ys, cx, cy, u, length_m):
    """Check 1 for one runway under each option: with all rules, and with the terrain alone."""
    grass = np.full(landcover.shape, GRASSLAND)        # "terrain only": pretend it's all grassland
    out = {}
    for name, settings in OPTIONS.items():
        score = score_runway(dem, landcover, xs, ys, cx, cy, u, length_m, settings)
        terrain = score_runway(dem, grass, xs, ys, cx, cy, u, length_m, settings)
        out[name] = {**score, "why": why_rejected(score), "terrain_ok": terrain["found"]}
    return out


# ============================================================================= CHECK 2: THE PICKS' FLATNESS
def yardstick(runway_results):
    """The typical real runway: the median of each flatness number over the runways with 3DEP data."""
    measured = [r["flatness"] for r in runway_results if r.get("flatness")]
    keys = ("median_slope_pct", "p95_slope_pct", "end_to_end_pct")
    return {k: round(float(np.median([m[k] for m in measured])), 2) for k in keys} | {"n": len(measured)}


def check_picks(prep, settings, to_lonlat):
    """Run the screen with `settings`, then measure every site it picks with bare-earth data."""
    sites, _, _ = w.run(prep, settings)
    return [{"rank": s["rank"], "x": s["x"], "y": s["y"],
             "screen_end_to_end_pct": s["end_to_end_grade_pct"],
             "flatness": site_flatness(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat)}
            for s in sites]


# ============================================================================= RUNNING BOTH CHECKS
def check_runway(row, to_utm, to_lonlat):
    """Everything about one real runway: where it is, check 1 under each option, and its flatness."""
    cx, cy, u, measured = runway_geometry(row, to_utm)
    listed = float(row.length_ft) * FT_TO_M
    base = {"airport": row.airport_ident, "name": row["name"], "runway": f"{row.le_ident}/{row.he_ident}",
            "surface": row.surface, "group": surface_group(row.surface), "length_m": round(listed),
            "measured_m": round(measured)}
    if abs(measured - listed) > LENGTH_MISMATCH * listed:
        return {**base, "tested": False}
    name = f"{row.airport_ident}_{row.le_ident}"
    half_m = listed / 2 + CHIP_MARGIN_M
    dem, landcover, xs, ys = load_chip(name, cx, cy, half_m, to_lonlat)
    bare, bxs, bys = load_3dep_chip(name, cx, cy, half_m, to_lonlat)
    return {**base, "tested": True,
            "options": score_all_options(dem, landcover, xs, ys, cx, cy, u, listed),
            "flatness": flatness(bare, bxs, bys, cx, cy, u, listed)}


def check_runways(runways, to_utm, to_lonlat):
    """check_runway() for each row, a few at a time because most of the work is downloading."""
    with ThreadPoolExecutor(DOWNLOADS_AT_ONCE) as pool:
        return list(pool.map(lambda row: check_runway(row, to_utm, to_lonlat),
                             [row for _, row in runways.iterrows()]))


def main():
    import pandas as pd
    from pyproj import Transformer

    import validation_report
    to_utm = Transformer.from_crs("EPSG:4326", place.UTM_CRS, always_xy=True)
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    if place.CENTER:
        check_place(to_utm, to_lonlat)
        return
    runways = load_runways()
    print(f"Check 1: {len(runways)} real runways")
    results = check_runways(runways, to_utm, to_lonlat)
    ruler = yardstick(results)
    held_out = load_runways(HELD_OUT_REGIONS, -180.0, HELD_OUT_EAST_EDGE_LON)
    print(f"Check 1 again, on {len(held_out)} held-out runways (Kansas and Nebraska)")
    held_out = check_runways(held_out, to_utm, to_lonlat)
    print("Check 2: the screen's picks, before and after the fix")
    prep = w.prepare()
    picks = {name: check_picks(prep, settings, to_lonlat) for name, settings in OPTIONS.items()}
    pd.json_normalize(results).to_csv("validation_runways.csv", index=False)
    pd.json_normalize(held_out).to_csv("validation_heldout.csv", index=False)
    pick_rows = [{"option": name, **p} for name, rows in picks.items() for p in rows]
    pd.json_normalize(pick_rows).to_csv("validation_picks.csv", index=False)
    validation_report.write(results, picks, ruler, held_out)
    print("Saved validation_report.md, validation_runways.csv, validation_heldout.csv, validation_picks.csv")


def check_place(to_utm, to_lonlat):
    """Check 1 for a place other than Limon, on the real runways nearest to it."""
    import pandas as pd

    import validation_report
    runways = nearest_runways(*place.CENTER)
    farthest = round(runways.km_away.max())
    print(f"Check 1: the {len(runways)} nearest real runways (up to {farthest} km away)")
    results = check_runways(runways, to_utm, to_lonlat)
    pd.json_normalize(results).to_csv(place.path("validation_runways.csv"), index=False)
    validation_report.write_place(results, farthest, place.path("validation_report.md"))
    print(f"Saved {place.path('validation_report.md')} and validation_runways.csv")


if __name__ == "__main__":
    main()
