"""
Soil check: what kind of ground each site sits on, and whether it floods.
(Run order: right after ground_check.py. Needs the internet the first time.)

WHY
  Flat, open land on the plains is often flat BECAUSE it's a creek bed or a seasonal pond. The screen's
  land cover comes from satellite photos, so a dry wash looks like any other grass. The USDA soil survey
  was made by people digging holes, and it records how often each soil floods.

WHAT IT DOES
  For each site in windrunner_candidates.csv: ask USDA which soils lie under the WHOLE strip and how much
  of the strip each one covers (the center point alone can land on a soil that covers 2% of it). It adds
  four columns to the CSV:
    soil_main            the soil under most of the strip
    soil_wet_pct         % of the strip on soil that floods or ponds in at least 5% of years
    soil_unsurveyed_pct  % of the strip the survey couldn't rate
    soil_check           "dry", "wet", "unsurveyed" or "no data"
  Like the ground check, it flags sites and never deletes them.

LIMITS
  Soil maps are drawn for fields, not runways: the lines between soils can be tens of meters off. And they
  don't measure strength, so "dry" doesn't mean the ground can carry a loaded WindRunner.

Data: USDA soil survey (SSURGO), from the Soil Data Access web service. US only, free, no key.
Run:
  python soil.py
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor

import windrunner_strip_finder as w
from aerial import runway_corners
from ground_check import CACHE_DIR, CANDIDATES

SOIL_URL = "https://SDMDataAccess.sc.egov.usda.gov/Tabular/post.rest"
SOIL_TIMEOUT_S = 60
QUERIES_AT_ONCE = 4              # each takes ~5 s; a few at a time is polite to a free service
SOIL_COLUMNS = ["soil_main", "soil_wet_pct", "soil_unsurveyed_pct", "soil_check"]

# USDA's classes: "Occasional" is a 5-50% chance of a flood in any year, "Frequent" is more than 50%.
# "Rare" (under 5%) isn't counted as wet. Ponding is counted the same way.
FLOODS = {"Occasional", "Frequent", "Very frequent"}
PONDS_PCT = 50                   # a soil counts as ponding if at least this % of it ponds that often
LAKE_BEDS = {"Playas", "Water"}  # always wet: some counties leave these unrated
FLAG_PCT = 5                     # flag a strip with more than this % wet (or unsurveyed). A judgment call:
                                 # below it, the overlap may only be a soil line drawn slightly off.

# Every soil touching the strip, with the area they share. The area is in square degrees, which is fine
# because only each soil's share of the total is used.
QUERY = """
SELECT s.area, mu.muname AS name, ma.drclassdcd AS drainage, ma.flodfreqdcd AS flooding,
       (SELECT SUM(c.comppct_r) FROM component c WHERE c.mukey = s.mukey AND EXISTS
         (SELECT 1 FROM comonth m WHERE m.cokey = c.cokey
          AND m.pondfreqcl IN ('Occasional', 'Frequent', 'Very frequent'))) AS ponding_pct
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
    body = {"format": "JSON+COLUMNNAME", "query": QUERY.format(strip=outline)}
    r = requests.post(SOIL_URL, json=body, timeout=SOIL_TIMEOUT_S)
    r.raise_for_status()
    table = r.json().get("Table", [])         # the first row holds the column names; no soils, no table
    return [dict(zip(table[0], row)) for row in table[1:]]


def site_soils(x, y, angle_deg, length_m, to_lonlat):
    """download_soils() for one site, cached."""
    lon, lat = to_lonlat.transform(x, y)
    path = os.path.join(CACHE_DIR, f"soil_{lon:.5f}_{lat:.5f}_{round(angle_deg)}_{round(length_m)}.json")
    if not os.path.exists(path):
        soils = download_soils(strip_outline(x, y, angle_deg, length_m, to_lonlat))
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(soils, f, indent=1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ============================================================================= MEASURING AND JUDGING
def short_name(soil):
    """"Weld silt loam, 0 to 3 percent slopes" -> "Weld silt loam"."""
    return " ".join(soil["name"].split(",")[0].split())        # some names have double spaces


def is_wet(soil):
    ponds = float(soil["ponding_pct"] or 0) >= PONDS_PCT
    return soil["flooding"] in FLOODS or ponds or short_name(soil) in LAKE_BEDS


def is_unsurveyed(soil):
    """No drainage and no flooding rating, e.g. "Area not surveyed, access denied"."""
    return not soil["drainage"] and not soil["flooding"] and not is_wet(soil)


def summarize(soils):
    """The SOIL_COLUMNS for one strip, from the soils under it."""
    total = sum(float(s["area"]) for s in soils)
    if not total:
        return dict(zip(SOIL_COLUMNS, [None, None, None, "no data"]))

    def share_pct(test):
        return round(100 * sum(float(s["area"]) for s in soils if test(s)) / total)
    wet, unsurveyed = share_pct(is_wet), share_pct(is_unsurveyed)
    return {"soil_main": short_name(soils[0]), "soil_wet_pct": wet, "soil_unsurveyed_pct": unsurveyed,
            "soil_check": verdict(wet, unsurveyed)}


def verdict(wet_pct, unsurveyed_pct):
    if wet_pct > FLAG_PCT:
        return "wet"
    return "unsurveyed" if unsurveyed_pct > FLAG_PCT else "dry"


def check_sites(sites):
    """The SOIL_COLUMNS for each of the screen's sites (a list of dicts). app.py uses this too."""
    from pyproj import Transformer
    to_lonlat = Transformer.from_crs(w.UTM_CRS, "EPSG:4326", always_xy=True)

    def check(s):
        return summarize(site_soils(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat))
    with ThreadPoolExecutor(QUERIES_AT_ONCE) as pool:
        return list(pool.map(check, sites))


def main(path=CANDIDATES):
    """Add the soil columns to the screen's table (replacing them if they're already there)."""
    import pandas as pd
    df = pd.read_csv(path).drop(columns=SOIL_COLUMNS, errors="ignore")
    df = df.join(pd.DataFrame(check_sites(df.to_dict("records")), columns=SOIL_COLUMNS, index=df.index))
    df.to_csv(path, index=False)
    print(df[["rank"] + SOIL_COLUMNS].to_string(index=False))
    print(f"Soil check of {len(df)} sites: {df['soil_check'].value_counts().to_dict()}. Saved {path}")


if __name__ == "__main__":
    main()
