"""
Road check: does a mapped road cross the strip?
(Run order: after soil.py. Needs the internet the first time.)

WHY
  The screen's land cover map is 10 m satellite data, resampled to 30 m: a 6 m gravel road usually
  vanishes in it. OpenStreetMap has the roads people have mapped, from highways down to farm tracks.
  A road across a strip means closing it, moving it, or building around it.

WHAT IT DOES
  Downloads every mapped road in the area once (cached), and for each site in windrunner_candidates.csv
  adds two columns:
    roads_crossing  the kinds of road that cross the strip, e.g. "track, unclassified" (OSM's names)
    road_check      "road crosses", "no mapped road" or "no data"
  Like the other checks, it flags sites and never deletes them.

HOW GOOD IS IT?
  On the 45 close-up photos of Limon's 15 sites, labelled by eye (photo_labels.json), it found 8 of the
  12 sections with a road, with 1 false alarm in 24. It misses unmapped farm tracks, so "no mapped road"
  is not "no road": the aerial photo is still the last word.

Data: OpenStreetMap (ODbL), through the free Overpass service.
Run:
  python roads.py
"""

import json
import os
import time

import numpy as np

import place
import windrunner_strip_finder as w
from ground_check import CANDIDATES

OVERPASS_URLS = ("https://overpass-api.de/api/interpreter",
                 "https://overpass.private.coffee/api/interpreter",     # mirrors, for when the first is busy or down
                 "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
OVERPASS_TIMEOUT_S = 120
OVERPASS_ROUNDS = 3
OVERPASS_WAIT_S = 20           # the free servers ask busy users to back off
CACHE_FILE = "osm_roads.json"
STEP_M = 5                     # points along each road this far apart, so a crossing between two far corners counts
NOT_BUILT = {"proposed", "construction", "abandoned", "razed"}      # mapped, but not a road on the ground
ROAD_COLUMNS = ["roads_crossing", "road_check"]


# ============================================================================= THE MAP'S ROADS
def overpass(query, wait_s=OVERPASS_WAIT_S):
    """
    The elements an Overpass query returns. A busy server can send an error page with an "OK" status, so
    only real JSON counts. Each round tries every server, then waits longer before the next.
    """
    import requests
    for attempt in range(OVERPASS_ROUNDS):
        for url in OVERPASS_URLS:
            try:
                r = requests.post(url, data={"data": query}, timeout=OVERPASS_TIMEOUT_S,
                                  headers={"User-Agent": "runway-finder"})
                if r.ok and r.headers.get("content-type", "").startswith("application/json"):
                    return r.json()["elements"]
            except requests.RequestException:
                pass                    # this server is down: try the next one
        time.sleep(wait_s * (attempt + 1))
    raise requests.ConnectionError(f"no Overpass server answered after {OVERPASS_ROUNDS} rounds")


def download_roads():
    """Every road in the place's area, as [{"kind": "track", "lon": [...], "lat": [...]}, ...], cached."""
    path = place.path(CACHE_FILE)
    if not os.path.exists(path):
        west, south, east, north = place.BBOX
        ways = overpass(f'[out:json][timeout:90];way["highway"]({south},{west},{north},{east});out geom;')
        roads = [{"kind": way["tags"]["highway"], "lon": [p["lon"] for p in way["geometry"]],
                  "lat": [p["lat"] for p in way["geometry"]]} for way in ways]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump(roads, f)
    with open(path) as f:
        return json.load(f)


def road_points(roads, to_utm):
    """[(kind, an N x 2 array of map points every STEP_M along it)], for the roads that are built."""
    found = []
    for road in roads:
        if road["kind"] in NOT_BUILT:
            continue
        x, y = to_utm.transform(road["lon"], road["lat"])
        pieces = [np.c_[np.linspace(x[i], x[i + 1], n), np.linspace(y[i], y[i + 1], n)]
                  for i in range(len(x) - 1)
                  for n in [max(2, int(np.hypot(x[i + 1] - x[i], y[i + 1] - y[i]) / STEP_M) + 1)]]
        if pieces:
            found.append((road["kind"], np.vstack(pieces)))
    return found


# ============================================================================= THE VERDICT
def crossing(x, y, angle_deg, length_m, points):
    """The kinds of road with a point inside the strip, sorted: ["track", ...]."""
    _, _, u = w.runway_ends(x, y, angle_deg, length_m)
    kinds = set()
    for kind, p in points:
        dx, dy = p[:, 0] - x, p[:, 1] - y
        along, across = dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]
        inside = (np.abs(along) <= length_m / 2) & (np.abs(across) <= w.STRIP_WIDTH_M / 2)
        if inside.any():
            kinds.add(kind)
    return sorted(kinds)


def check_sites(sites):
    """The ROAD_COLUMNS for each site (a list of dicts with x, y, angle_deg, strip_length_m)."""
    from pyproj import Transformer
    to_utm = Transformer.from_crs("EPSG:4326", place.UTM_CRS, always_xy=True)
    points = road_points(download_roads(), to_utm)
    result = []
    for s in sites:
        kinds = crossing(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], points)
        result.append({"roads_crossing": ", ".join(kinds) or None,
                       "road_check": "road crosses" if kinds else "no mapped road"})
    return result


def main():
    """Add the road columns to the screen's table (replacing them if they're already there)."""
    import pandas as pd
    import requests
    path = place.path(CANDIDATES)
    df = pd.read_csv(path).drop(columns=ROAD_COLUMNS, errors="ignore")
    try:
        found = check_sites(df.to_dict("records"))
    except requests.RequestException as e:
        raise SystemExit(f"OpenStreetMap's Overpass service isn't answering ({type(e).__name__}). Nothing was "
                         "changed; run python roads.py again later.") from None
    df = df.join(pd.DataFrame(found, columns=ROAD_COLUMNS, index=df.index))
    df.to_csv(path, index=False)
    print(df[["rank"] + ROAD_COLUMNS].to_string(index=False))
    print(f"Road check of {len(df)} sites: {df['road_check'].value_counts().to_dict()}. Saved {path}")


if __name__ == "__main__":
    main()
