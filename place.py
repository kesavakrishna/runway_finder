"""
Where the screen looks: Limon, Colorado by default, or any place in the lower 48 states.

  python run_all.py --place "41.60,-94.90"        # latitude,longitude of the middle of the area

run_all.py passes the place to each step through the RUNWAY_PLACE environment variable. Everything that
depends on the place is worked out here: the area to load (the same size as Limon's), the map projection,
and a folder of its own (places/41.600_-94.900), so no place overwrites another's maps or results.
Limon keeps its files in the project folder, where the other scripts expect them.

LIMITS
  The flatness rule was tuned and tested on the high plains only (see validate.py). Elsewhere, treat the
  sites as a first guess.
"""

import math
import os

PLACE_ENV = "RUNWAY_PLACE"
LOWER_48 = {"lat": (24.5, 49.5), "lon": (-125.0, -66.5)}
BOX_WIDTH_KM, BOX_HEIGHT_KM = 52, 44        # the size of the Limon area
KM_PER_DEGREE = 111.32                      # of latitude; a degree of longitude shrinks toward the poles

# Downloads that mean the same everywhere (airport lists, one station's winds) are kept once, for all places.
SHARED_CACHE = "validation_cache"

LIMON_BBOX = [-103.95, 39.05, -103.35, 39.45]       # [min_lon, min_lat, max_lon, max_lat]


def parse(text):
    """'41.60,-94.90' -> (41.6, -94.9). Raises ValueError, saying what's wrong, for anything else."""
    try:
        lat, lon = (float(part) for part in text.split(","))
    except ValueError:
        raise ValueError(f"a place is latitude,longitude, such as 41.60,-94.90 (got {text!r})") from None
    lat_ok = LOWER_48["lat"][0] <= lat <= LOWER_48["lat"][1]
    lon_ok = LOWER_48["lon"][0] <= lon <= LOWER_48["lon"][1]
    if not (lat_ok and lon_ok):
        raise ValueError(f"{text} is outside the lower 48 US states (latitude first, then longitude)")
    return lat, lon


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
    return os.path.join("places", f"{lat:.3f}_{lon:.3f}")


def path(name):
    """Where this place keeps a file: the project folder for Limon, its own folder for anywhere else."""
    if CENTER is None:
        return name
    os.makedirs(FOLDER, exist_ok=True)
    return os.path.join(FOLDER, name)


# The current place, decided once when a script starts. CENTER is None for Limon.
_text = os.environ.get(PLACE_ENV, "")
CENTER = parse(_text) if _text else None
BBOX = bbox_around(*CENTER) if CENTER else LIMON_BBOX
UTM_CRS = utm_crs((BBOX[0] + BBOX[2]) / 2)
FOLDER = folder_name(*CENTER) if CENTER else ""
