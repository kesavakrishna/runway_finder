"""
Ask a public ArcGIS map service what lies under a strip. The land, airspace and water checks all use this.

Each answer is cached per strip, so a second run needs no internet. The cache name includes a hash of the
question, so changing a check's query asks again instead of reading an old answer.
"""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

import place
from aerial import runway_corners
from ground_check import CACHE_DIR, CANDIDATES

TIMEOUT_S = 60
QUERIES_AT_ONCE = 4


def features_under(url, fields, name, x, y, angle_deg, length_m, to_lonlat, where="1=1", distance_m=0):
    """The attributes of every feature in the layer at url that the strip overlaps or comes within distance_m of."""
    question = json.dumps([url, fields, where, distance_m])
    tag = hashlib.sha256(question.encode()).hexdigest()[:8]
    lon, lat = to_lonlat.transform(x, y)
    path = os.path.join(place.path(CACHE_DIR),
                        f"{name}_{tag}_{lon:.5f}_{lat:.5f}_{round(angle_deg)}_{round(length_m)}.json")
    if not os.path.exists(path):
        import requests
        corners = [list(to_lonlat.transform(*c)) for c in runway_corners(x, y, angle_deg, length_m)]
        shape = {"rings": [corners + corners[:1]], "spatialReference": {"wkid": 4326}}
        reach = {"distance": distance_m, "units": "esriSRUnit_Meter"} if distance_m else {}  # some servers refuse even 0
        r = requests.post(url + "/query", timeout=TIMEOUT_S, data={
            "geometry": json.dumps(shape), "geometryType": "esriGeometryPolygon", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "where": where, "outFields": fields,
            "returnGeometry": "false", "f": "json", **reach})
        r.raise_for_status()
        reply = r.json()
        if "error" in reply:                      # Esri reports errors inside an "OK" reply
            raise OSError(f"{name}: {reply['error'].get('message') or reply['error'].get('code')}")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([feature["attributes"] for feature in reply["features"]], f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def each_site(look_up, sites):
    """look_up(site, to_lonlat) for every site (dicts with x, y, angle_deg, strip_length_m), a few at a time."""
    from pyproj import Transformer
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    with ThreadPoolExecutor(QUERIES_AT_ONCE) as pool:
        return list(pool.map(lambda s: look_up(s, to_lonlat), sites))


def strip(site, to_lonlat):
    """A site's strip, as the arguments features_under needs after url, fields and name."""
    return site["x"], site["y"], site["angle_deg"], site["strip_length_m"], to_lonlat


def add_columns(columns, check_sites, service):
    """Add one check's columns to the screen's table, replacing old ones. Changes nothing if the service is down."""
    import pandas as pd
    import requests
    path = place.path(CANDIDATES)
    df = pd.read_csv(path).drop(columns=columns, errors="ignore")
    try:
        found = check_sites(df.to_dict("records"))
    except (requests.RequestException, OSError) as e:
        raise SystemExit(f"The {service} service isn't answering ({type(e).__name__}). Nothing was changed; "
                         "try again later.") from None
    df = df.join(pd.DataFrame(found, columns=columns, index=df.index))
    df.to_csv(path, index=False)
    print(df[["rank"] + columns].to_string(index=False))
    print(f"{service} check of {len(df)} sites: {df[columns[-1]].value_counts().to_dict()}. Saved {path}")
