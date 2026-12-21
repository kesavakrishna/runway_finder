"""
Land check: who manages the land under each strip?
(Run order: after roads.py. Needs the internet the first time.)

WHY
  A site on state trust land means one landlord to talk to; on federal land, a federal agency's rules; on
  private land, the owners of every field the strip crosses. That changes how hard a site is to get.

WHAT IT DOES
  Asks the Protected Areas Database of the US (PAD-US, by USGS) which public or protected areas the strip
  overlaps, and adds two columns to windrunner_candidates.csv:
    land_managers  who manages them, e.g. "Colorado State Land Board"
    land_check     "private", or the kind of manager: "state", "federal", "tribal", "local government",
                   "private easement" (private land with a conservation easement), or "no data"
  PAD-US lists public and protected land, so a strip it doesn't list is almost certainly private. It
  doesn't name private owners: that takes the county's parcel records.

Data: USGS PAD-US v3.0 (public domain), through Esri's web service. Free, no key.
Run:
  python land.py
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor

import place
from aerial import runway_corners
from ground_check import CACHE_DIR, CANDIDATES

PADUS_URL = "https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/Manager_Name/FeatureServer/0"
PADUS_TIMEOUT_S = 60
QUERIES_AT_ONCE = 4
LAND_COLUMNS = ["land_managers", "land_check"]
KINDS = {"FED": "federal", "STAT": "state", "TRIB": "tribal", "LOC": "local government", "DIST": "local government",
         "NGO": "nonprofit", "PVT": "private easement", "JNT": "joint", "UNK": "unknown manager"}


def areas_under(x, y, angle_deg, length_m, to_lonlat):
    """The PAD-US areas the strip overlaps: [{"Mang_Type": "STAT", "Mang_Name": "SLB", ...}, ...], cached."""
    lon, lat = to_lonlat.transform(x, y)
    path = os.path.join(place.path(CACHE_DIR), f"land_{lon:.5f}_{lat:.5f}_{round(angle_deg)}_{round(length_m)}.json")
    if not os.path.exists(path):
        import requests
        corners = [list(to_lonlat.transform(*c)) for c in runway_corners(x, y, angle_deg, length_m)]
        shape = {"rings": [corners + corners[:1]], "spatialReference": {"wkid": 4326}}
        r = requests.post(PADUS_URL + "/query", timeout=PADUS_TIMEOUT_S, data={
            "geometry": json.dumps(shape), "geometryType": "esriGeometryPolygon", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "outFields": "Mang_Type,Mang_Name,Unit_Nm",
            "returnGeometry": "false", "f": "json"})
        r.raise_for_status()
        reply = r.json()
        if "error" in reply:                      # Esri reports errors inside an "OK" reply
            raise OSError(f"PAD-US: {reply['error'].get('message')}")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([a["attributes"] for a in reply["features"]], f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def manager_names():
    """PAD-US's codes for managers, in words: {"SLB": "State Land Board", ...}, downloaded once."""
    path = os.path.join(place.SHARED_CACHE, "padus_managers.json")
    if not os.path.exists(path):
        import requests
        fields = requests.get(PADUS_URL, params={"f": "json"}, timeout=PADUS_TIMEOUT_S).json()["fields"]
        domain = next(f["domain"] for f in fields if f["name"] == "Mang_Name")
        os.makedirs(place.SHARED_CACHE, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({v["code"]: v["name"] for v in domain["codedValues"]}, f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def summarize(areas, names):
    """The LAND_COLUMNS for one strip, from the PAD-US areas under it."""
    if not areas:
        return {"land_managers": None, "land_check": "private"}
    managers = sorted({names.get(a["Mang_Name"], a["Mang_Name"]) for a in areas})
    kinds = sorted({KINDS.get(a["Mang_Type"], a["Mang_Type"]) for a in areas})
    return {"land_managers": ", ".join(managers), "land_check": ", ".join(kinds)}


def check_sites(sites):
    """The LAND_COLUMNS for each site (a list of dicts with x, y, angle_deg, strip_length_m)."""
    from pyproj import Transformer
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    names = manager_names()
    with ThreadPoolExecutor(QUERIES_AT_ONCE) as pool:
        found = pool.map(lambda s: areas_under(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat), sites)
        return [summarize(areas, names) for areas in found]


def main():
    """Add the land columns to the screen's table (replacing them if they're already there)."""
    import pandas as pd
    import requests
    path = place.path(CANDIDATES)
    df = pd.read_csv(path).drop(columns=LAND_COLUMNS, errors="ignore")
    try:
        found = check_sites(df.to_dict("records"))
    except (requests.RequestException, OSError) as e:
        raise SystemExit(f"The PAD-US service isn't answering ({type(e).__name__}). Nothing was changed; "
                         "run python land.py again later.") from None
    df = df.join(pd.DataFrame(found, columns=LAND_COLUMNS, index=df.index))
    df.to_csv(path, index=False)
    print(df[["rank"] + LAND_COLUMNS].to_string(index=False))
    print(f"Land check of {len(df)} sites: {df['land_check'].value_counts().to_dict()}. Saved {path}")


if __name__ == "__main__":
    main()
