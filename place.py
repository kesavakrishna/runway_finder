"""
Where the screen looks: Limon, Colorado by default, or any place in the lower 48 states.

  python run_all.py --place "Sweetwater, TX"
  python run_all.py --place "41.60,-94.90"        # latitude,longitude of the middle of the area

This module holds the CURRENT place, and everything that depends on it: the area to load (the same size as
Limon's), the map projection, and a folder of its own (places/41.600_-94.900), so no place overwrites
another's maps or results. Limon keeps its files in the project folder. The other scripts ask this module
each time (place.BBOX, place.path(...)), so the app can switch places while it runs.
run_all.py tells each step the place through two environment variables.

LIMITS
  The flatness rule was tuned on the high plains. validate.py tests it on the real runways nearest to each
  new place; read that report before trusting the sites.
"""

import json
import math
import os

PLACE_ENV, NAME_ENV = "RUNWAY_PLACE", "RUNWAY_PLACE_NAME"
HERE = os.path.dirname(os.path.abspath(__file__))
PLACES_DIR = "places"
INFO_FILE = "place.json"                    # in each place's folder: its name and coordinates
LOWER_48 = {"lat": (24.5, 49.5), "lon": (-125.0, -66.5)}
BOX_WIDTH_KM, BOX_HEIGHT_KM = 52, 44        # the size of the Limon area
KM_PER_DEGREE = 111.32                      # of latitude; a degree of longitude shrinks toward the poles

# Downloads that mean the same everywhere (airport lists, one station's winds) are kept once, for all places.
SHARED_CACHE = "validation_cache"

LIMON = "Limon, Colorado"
LIMON_BBOX = [-103.95, 39.05, -103.35, 39.45]       # [min_lon, min_lat, max_lon, max_lat]

SEARCH_URL = "https://nominatim.openstreetmap.org/search"      # OpenStreetMap's free place search
SEARCH_HEADERS = {"User-Agent": "airstrip-screen-demo"}        # it refuses requests without a name
SEARCH_TIMEOUT_S = 30


# ============================================================================= FINDING A PLACE
def find(text):
    """
    "Sweetwater, TX" or "32.47,-100.41" -> (latitude, longitude, name).
    Raises ValueError, saying what's wrong, if there's no such place in the lower 48 states.
    """
    if any(ch.isalpha() for ch in text):
        return search(text)
    lat, lon = parse(text)
    return lat, lon, f"{lat:.2f}, {lon:.2f}"


def parse(text):
    """'41.60,-94.90' -> (41.6, -94.9). Raises ValueError, saying what's wrong, for anything else."""
    try:
        lat, lon = (float(part) for part in text.split(","))
    except ValueError:
        raise ValueError(f"a place is a town and state, or latitude,longitude (got {text!r})") from None
    lat_ok = LOWER_48["lat"][0] <= lat <= LOWER_48["lat"][1]
    lon_ok = LOWER_48["lon"][0] <= lon <= LOWER_48["lon"][1]
    if not (lat_ok and lon_ok):
        raise ValueError(f"{text} is outside the lower 48 US states (latitude first, then longitude)")
    return lat, lon


def search(town):
    """Look a town up by name: (latitude, longitude, the full name found)."""
    import requests
    query = {"q": town, "format": "json", "countrycodes": "us", "limit": 1}
    r = requests.get(SEARCH_URL, params=query, headers=SEARCH_HEADERS, timeout=SEARCH_TIMEOUT_S)
    r.raise_for_status()
    if not r.json():
        raise ValueError(f"no US place called {town!r} was found; try adding the state")
    found = r.json()[0]
    lat, lon = parse(f"{float(found['lat']):.3f},{float(found['lon']):.3f}")
    parts = found["display_name"].removesuffix(", United States").split(", ")
    return lat, lon, ", ".join(part for part in parts if not part.isdigit())        # drop the ZIP code


# ============================================================================= WHAT DEPENDS ON THE PLACE
def bbox_around(lat, lon):
    """A Limon-sized area centered on the place: [min_lon, min_lat, max_lon, max_lat]."""
    half_lat = BOX_HEIGHT_KM / 2 / KM_PER_DEGREE
    half_lon = BOX_WIDTH_KM / 2 / (KM_PER_DEGREE * math.cos(math.radians(lat)))
    return [lon - half_lon, lat - half_lat, lon + half_lon, lat + half_lat]


def utm_crs(lon):
    """The UTM map projection for a longitude. Zones are 6 degrees wide; Limon's is 13 (EPSG:32613)."""
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{32600 + zone}"


def folder_name(lat, lon):
    return os.path.join(PLACES_DIR, f"{lat:.3f}_{lon:.3f}")


def use(center=None, name=""):
    """Make (latitude, longitude) the current place. No center means Limon."""
    global CENTER, NAME, BBOX, UTM_CRS, FOLDER
    CENTER = center
    NAME = name or (f"{center[0]:.2f}, {center[1]:.2f}" if center else LIMON)
    BBOX = bbox_around(*center) if center else LIMON_BBOX
    UTM_CRS = utm_crs((BBOX[0] + BBOX[2]) / 2)
    FOLDER = folder_name(*center) if center else ""


def path(name):
    """Where this place keeps a file: the project folder for Limon, its own folder for anywhere else."""
    if CENTER is None:
        return name
    os.makedirs(FOLDER, exist_ok=True)
    return os.path.join(FOLDER, name)


# ============================================================================= THE PLACES SCREENED SO FAR
def remember():
    """Save this place's name and coordinates, so the app can list it. Limon is always listed."""
    if CENTER:
        with open(path(INFO_FILE), "w", encoding="utf-8") as f:
            json.dump({"name": NAME, "lat": CENTER[0], "lon": CENTER[1]}, f)


def screened():
    """{name: (latitude, longitude)} of every place screened so far, Limon (None) first."""
    places = {LIMON: None}
    base = os.path.join(HERE, PLACES_DIR)
    for folder in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        info_path = os.path.join(base, folder, INFO_FILE)
        if os.path.exists(info_path):
            with open(info_path, encoding="utf-8") as f:
                info = json.load(f)
            places[info["name"]] = (info["lat"], info["lon"])
    return places


# The place a script starts with: the one run_all.py passed on, or Limon.
_from_run_all = os.environ.get(PLACE_ENV, "")
use(parse(_from_run_all) if _from_run_all else None, os.environ.get(NAME_ENV, ""))
