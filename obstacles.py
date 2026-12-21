"""
Obstacles other than wind turbines that can block a runway's approach: power lines and anything the FAA lists.
(Used by windrunner_strip_finder.py's approach check, which verifies REQ-013.)

WHY
  The approach check started with wind turbines only. But a power line across the approach is just as
  dangerous, and harder to see from the cockpit. So the same landing ramp is now checked against:
    - power lines mapped on OpenStreetMap, as points every 30 m along each line, and
    - the FAA's Digital Obstacle File: towers, masts, stacks and buildings that were reported to the FAA
      because they are tall (usually over 200 ft) or near an airport. Its wind turbines are left out:
      the turbine database already has them.

ASSUMPTION
  OpenStreetMap seldom says how tall a line is, so a line without a "height" is given a typical height:
  LINE_HEIGHT_M for a transmission line, MINOR_LINE_HEIGHT_M for a local distribution line.

Data: OpenStreetMap (ODbL), through Overpass. FAA Digital Obstacle File (public), updated daily.
"""

import io
import json
import os
import re
import zipfile

import numpy as np

import place
from roads import overpass

DOF_URL = "https://aeronav.faa.gov/Obst_Data/DAILY_DOF_DAT.ZIP"
DOF_CACHE = "faa_obstacles.npz"
POWER_CACHE = "osm_power_lines.json"
FEET = 0.3048
LINE_HEIGHT_M = 35              # a typical steel transmission tower
MINOR_LINE_HEIGHT_M = 12        # a typical wooden distribution pole
STEP_M = 30                     # one point every 30 m along a line: one per map square
MARGIN_DEG = 0.1                # like the turbines: obstacles ~10 km past the map edge can block an approach
LEFT_OUT = ("WINDMILL", "WIND TURBINE")      # already in the turbine database
# One obstacle line: ... 39 05 06.80N 103 41 38.20W TOWER              1 00200 05700 ...
DOF_LINE = re.compile(r"(\d\d) (\d\d) (\d\d\.\d\d)([NS]) (\d{3}) (\d\d) (\d\d\.\d\d)([EW]) (.{18}) \d (\d{5}) ")


# ============================================================================= FAA
def read_dof(text):
    """Every obstacle in the FAA file as (lon, lat, height above ground in m, type), turbines left out."""
    found = []
    for m in DOF_LINE.finditer(text):
        kind = m[9].strip()
        if kind in LEFT_OUT:
            continue
        lat = (int(m[1]) + int(m[2]) / 60 + float(m[3]) / 3600) * (1 if m[4] == "N" else -1)
        lon = (int(m[5]) + int(m[6]) / 60 + float(m[7]) / 3600) * (1 if m[8] == "E" else -1)
        found.append((lon, lat, int(m[10]) * FEET, kind))
    return found


def faa_obstacles():
    """lon, lat, height arrays of the whole country's FAA obstacles, downloaded once (15 MB) and kept."""
    path = os.path.join(place.SHARED_CACHE, DOF_CACHE)
    if not os.path.exists(path):
        import requests
        r = requests.get(DOF_URL, timeout=300)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            text = z.read(z.namelist()[0]).decode("latin-1")
        lon, lat, height, _ = zip(*read_dof(text))
        os.makedirs(place.SHARED_CACHE, exist_ok=True)
        np.savez_compressed(path, lon=lon, lat=lat, height=height)
    with np.load(path) as z:
        return z["lon"], z["lat"], z["height"]


# ============================================================================= POWER LINES
def line_height(tags):
    """A line's height in meters: its own "height" tag if it has a plain number, else a typical one."""
    try:
        return float(tags.get("height", "").replace("m", "").strip())
    except ValueError:
        return LINE_HEIGHT_M if tags.get("power") == "line" else MINOR_LINE_HEIGHT_M


def power_lines(box):
    """[{"height": m, "lon": [...], "lat": [...]}, ...] for every power line in box, downloaded once per place."""
    path = place.path(POWER_CACHE)
    if not os.path.exists(path):
        west, south, east, north = box
        ways = overpass(f'[out:json][timeout:90];way["power"~"^(line|minor_line)$"]'
                        f'({south},{west},{north},{east});out geom;')
        lines = [{"height": line_height(w.get("tags", {})), "lon": [p["lon"] for p in w["geometry"]],
                  "lat": [p["lat"] for p in w["geometry"]]} for w in ways]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump(lines, f)
    with open(path) as f:
        return json.load(f)


def along_lines(lines, to_utm, step_m=STEP_M):
    """The lines as points every step_m: x, y, height arrays in map meters."""
    xs, ys, hs = [], [], []
    for line in lines:
        x, y = to_utm.transform(line["lon"], line["lat"])
        for i in range(len(x) - 1):
            n = max(2, int(np.hypot(x[i + 1] - x[i], y[i + 1] - y[i]) / step_m) + 1)
            xs.append(np.linspace(x[i], x[i + 1], n))
            ys.append(np.linspace(y[i], y[i + 1], n))
            hs.append(np.full(n, line["height"]))
    if not xs:
        return np.zeros(0), np.zeros(0), np.zeros(0)
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(hs)


# ============================================================================= BOTH
def load(to_utm):
    """Every obstacle near the place as (x, y, height) in map meters, the way the screen holds turbines."""
    west, south, east, north = place.BBOX
    box = (west - MARGIN_DEG, south - MARGIN_DEG, east + MARGIN_DEG, north + MARGIN_DEG)
    lon, lat, height = faa_obstacles()
    near = (lon >= box[0]) & (lon <= box[2]) & (lat >= box[1]) & (lat <= box[3])
    fx, fy = to_utm.transform(lon[near], lat[near])
    px, py, ph = along_lines(power_lines(box), to_utm)
    print(f"Loaded {near.sum()} FAA obstacles and {len(px)} power line points")
    return np.concatenate([fx, px]), np.concatenate([fy, py]), np.concatenate([height[near], ph])
