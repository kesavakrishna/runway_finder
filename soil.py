"""
Soil check: what kind of ground each site sits on, and whether it floods.
(Run order: right after ground_check.py. Needs the internet the first time.)

WHY
  Flat, open land is often flat BECAUSE it's a creek bed or a seasonal pond. The screen already avoids soil
  that floods (soil_map.py), but its copy of the survey is from 2020 and can't say how often ground ponds. This
  asks USDA's live survey about each strip, so it's a second look at the screen's own choice.

WHAT IT DOES
  For each site in windrunner_candidates.csv: ask USDA which soils lie under the WHOLE strip and how much
  of the strip each one covers (the center point alone can land on a soil that covers 2% of it). It adds
  six columns to the CSV:
    soil_main            the soil under most of the strip
    soil_wet_pct         % of the strip on soil that floods or ponds in at least 5% of years
    soil_unsurveyed_pct  % of the strip the survey couldn't rate
    soil_check           "dry", "wet", "unsurveyed" or "no data"
    soil_weak_pct        % of the strip on soil USDA rates "very limited" for unpaved roads (low strength,
                         shrink-swell, frost heave...): poor performance and high upkeep expected
    soil_strength        "firm" (at most 5% weak), "weak" or "no data"
    soil_aashto          the engineering class (AASHTO) of the soil 50 cm down, under most of the strip
    soil_subgrade        what that class means for a strip's base: "good" (sand and gravel, A-1 to A-3),
                         "fair" (silt, A-4 and A-5), "poor" (clay, A-6 and A-7: soft and swelling when wet)
                         or "no data"
  Like the ground check, it flags sites and never deletes them.

LIMITS
  Soil maps are drawn for fields, not runways: the lines between soils can be tens of meters off. The road
  rating is the closest thing the survey has to "can it carry an aircraft", but it's written for cars and
  trucks on unpaved roads, so "firm" is a first screen, not a bearing test for a loaded WindRunner.

Data: USDA soil survey (SSURGO), from the Soil Data Access web service. US only, free, no key.
Run:
  python soil.py
"""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

import place
from aerial import runway_corners
from ground_check import CACHE_DIR, CANDIDATES
from soil_map import FLOODS, LAKE_BEDS, short_name

SOIL_URL = "https://SDMDataAccess.sc.egov.usda.gov/Tabular/post.rest"
SOIL_TIMEOUT_S = 60
QUERIES_AT_ONCE = 4              # each takes ~5 s; a few at a time is polite to a free service
SOIL_COLUMNS = ["soil_main", "soil_wet_pct", "soil_unsurveyed_pct", "soil_check", "soil_weak_pct", "soil_strength",
                "soil_aashto", "soil_subgrade"]
ROAD_RULE = "ENG - Unpaved Local Roads and Streets"      # USDA's rating closest to an unpaved airstrip
SUBGRADE_DEPTH_CM = 50           # below the topsoil, which is stripped: where a strip's gravel base would sit
# AASHTO's own rating of each group as a subgrade is "excellent to good" for A-1 to A-3 and "fair to poor"
# for A-4 to A-7; splitting the second into silt (fair) and clay (poor) is our reading of the usual advice.
SUBGRADE = {"A-1": "good", "A-2": "good", "A-3": "good", "A-4": "fair", "A-5": "fair", "A-6": "poor", "A-7": "poor"}

# Ponding is judged like flooding (see soil_map.py): only if it happens in at least 5% of years.
PONDS_PCT = 50                   # a soil counts as ponding if at least this % of it ponds that often
FLAG_PCT = 5                     # flag a strip with more than this % wet (or unsurveyed). A judgment call:
                                 # below it, the overlap may only be a soil line drawn slightly off.

# Every soil touching the strip, with the area they share. The area is in square degrees, which is fine
# because only each soil's share of the total is used.
QUERY = """
SELECT s.area, mu.muname AS name, ma.drclassdcd AS drainage, ma.flodfreqdcd AS flooding,
       (SELECT SUM(c.comppct_r) FROM component c WHERE c.mukey = s.mukey AND EXISTS
         (SELECT 1 FROM comonth m WHERE m.cokey = c.cokey
          AND m.pondfreqcl IN ('Occasional', 'Frequent', 'Very frequent'))) AS ponding_pct,
       (SELECT SUM(CASE WHEN ci.interphrc = 'Very limited' THEN c.comppct_r ELSE 0 END)
        FROM component c JOIN cointerp ci ON ci.cokey = c.cokey
        WHERE c.mukey = s.mukey AND ci.mrulename = '{road_rule}' AND ci.ruledepth = 0) AS weak_pct,
       (SELECT TOP 1 ca.aashtocl FROM component c JOIN chorizon h ON h.cokey = c.cokey
        JOIN chaashto ca ON ca.chkey = h.chkey
        WHERE c.mukey = s.mukey AND h.hzdept_r <= {depth} AND h.hzdepb_r > {depth} AND ca.rvindicator = 'Yes'
        ORDER BY c.comppct_r DESC) AS aashto
FROM (SELECT p.mukey, SUM(p.mupolygongeo.STIntersection(strip.shape).STArea()) AS area
      FROM mupolygon p, (SELECT geometry::STGeomFromText('{strip}', 4326) AS shape) strip
      WHERE p.mupolygongeo.STIntersects(strip.shape) = 1
      GROUP BY p.mukey) s
JOIN mapunit mu ON mu.mukey = s.mukey
JOIN muaggatt ma ON ma.mukey = s.mukey
ORDER BY s.area DESC"""


# ============================================================================= ASKING USDA
def strip_outline(x, y, angle_deg, length_m, to_lonlat):
    """The runway rectangle as text the soil service reads: POLYGON((lon lat, lon lat, ...))."""
    corners = runway_corners(x, y, angle_deg, length_m)
    points = [to_lonlat.transform(*corner) for corner in corners + corners[:1]]    # back to the start
    return "POLYGON((" + ", ".join(f"{lon:.6f} {lat:.6f}" for lon, lat in points) + "))"


def download_soils(outline):
    """The soils under one strip, biggest first: [{"area", "name", "drainage", "flooding", ...}, ...]."""
    import requests
    body = {"format": "JSON+COLUMNNAME", "query": QUERY.format(strip=outline, road_rule=ROAD_RULE, depth=SUBGRADE_DEPTH_CM)}
    r = requests.post(SOIL_URL, json=body, timeout=SOIL_TIMEOUT_S)
    r.raise_for_status()
    table = r.json().get("Table", [])         # the first row holds the column names; no soils, no table
    return [dict(zip(table[0], row)) for row in table[1:]]


def site_soils(x, y, angle_deg, length_m, to_lonlat):
    """download_soils() for one site, cached."""
    lon, lat = to_lonlat.transform(x, y)
    asked = hashlib.sha256(QUERY.encode()).hexdigest()[:6]          # a changed question is asked again
    path = os.path.join(place.path(CACHE_DIR), f"soil_{asked}_{lon:.5f}_{lat:.5f}_{round(angle_deg)}_{round(length_m)}.json")
    if not os.path.exists(path):
        soils = download_soils(strip_outline(x, y, angle_deg, length_m, to_lonlat))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(soils, f, indent=1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ============================================================================= MEASURING AND JUDGING
def is_wet(soil):
    ponds = float(soil["ponding_pct"] or 0) >= PONDS_PCT
    return soil["flooding"] in FLOODS or ponds or short_name(soil["name"]) in LAKE_BEDS


def is_unsurveyed(soil):
    """No drainage and no flooding rating, e.g. "Area not surveyed, access denied"."""
    return not soil["drainage"] and not soil["flooding"] and not is_wet(soil)


def summarize(soils):
    """The SOIL_COLUMNS for one strip, from the soils under it."""
    total = sum(float(s["area"]) for s in soils)
    if not total:
        return dict(zip(SOIL_COLUMNS, [None, None, None, "no data", None, "no data", None, "no data"]))

    def share_pct(test):
        return round(100 * sum(float(s["area"]) for s in soils if test(s)) / total)
    wet, unsurveyed = share_pct(is_wet), share_pct(is_unsurveyed)
    # weak_pct is how much of a soil mix is the weak kind; None means USDA didn't rate that soil for roads.
    rated = [s for s in soils if s.get("weak_pct") is not None]
    weak = round(sum(float(s["area"]) * float(s["weak_pct"]) / 100 for s in rated) / total * 100) if rated else None
    return {"soil_main": short_name(soils[0]["name"]), "soil_wet_pct": wet, "soil_unsurveyed_pct": unsurveyed,
            "soil_check": verdict(wet, unsurveyed), "soil_weak_pct": weak,
            "soil_strength": "no data" if weak is None else "firm" if weak <= FLAG_PCT else "weak",
            **subgrade(soils)}


def subgrade(soils):
    """The AASHTO class covering most of the strip (the dominant soil of each map unit) and what it means."""
    area = {}
    for s in soils:
        if s.get("aashto"):
            area[s["aashto"]] = area.get(s["aashto"], 0) + float(s["area"])
    if not area:
        return {"soil_aashto": None, "soil_subgrade": "no data"}
    main = max(area, key=area.get)
    return {"soil_aashto": main, "soil_subgrade": SUBGRADE.get(main[:3], "no data")}     # "A-7-6" -> "A-7"


def verdict(wet_pct, unsurveyed_pct):
    if wet_pct > FLAG_PCT:
        return "wet"
    return "unsurveyed" if unsurveyed_pct > FLAG_PCT else "dry"


def check_sites(sites):
    """The SOIL_COLUMNS for each of the screen's sites (a list of dicts). app.py uses this too."""
    from pyproj import Transformer
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)

    def check(s):
        return summarize(site_soils(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat))
    with ThreadPoolExecutor(QUERIES_AT_ONCE) as pool:
        return list(pool.map(check, sites))


def main():
    """Add the soil columns to the screen's table (replacing them if they're already there)."""
    import pandas as pd
    import requests
    path = place.path(CANDIDATES)
    df = pd.read_csv(path).drop(columns=SOIL_COLUMNS, errors="ignore")
    try:
        found = check_sites(df.to_dict("records"))
    except requests.RequestException as e:
        raise SystemExit(f"USDA's soil service isn't answering ({type(e).__name__}). Nothing was changed; "
                         "run python soil.py again later.") from None
    df = df.join(pd.DataFrame(found, columns=SOIL_COLUMNS, index=df.index))
    df.to_csv(path, index=False)
    print(df[["rank"] + SOIL_COLUMNS].to_string(index=False))
    print(f"Soil check of {len(df)} sites: {df['soil_check'].value_counts().to_dict()}. Saved {path}")


if __name__ == "__main__":
    main()
