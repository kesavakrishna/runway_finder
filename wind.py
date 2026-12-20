"""
Wind coverage: how much of the time a runway pointing a given way would have an acceptable crosswind.
(Used by windrunner_strip_finder.py to give each site a wind_coverage_pct, which verifies REQ-010.)

THE IDEA
  An aircraft can land with only so much wind blowing across the runway. For each hour of five years
  of real observations from the area's airport weather station (for Limon that's LIC, inside the study
  area; for any other place, the nearest one with enough reports), the crosswind
  on a runway is the wind speed times sin(the angle between the wind and the runway). Coverage is the
  share of hours when that's within the limit. FAA siting guidance asks for 95%, which is REQ-010.

ASSUMPTION
  CROSSWIND_LIMIT_KT = 20 knots: the FAA's design value for the largest aircraft (AC 150/5300-13B).
  The WindRunner's own limit isn't public. It matters: at 20 knots every heading here is covered at
  least 97% of the time, but at 16 knots east-west runways drop to about 93% and would fail REQ-010.

DATA
  Hourly METAR reports (directions are true north, speeds in knots) from the Iowa Environmental Mesonet's
  free ASOS archive, downloaded once and cached.
"""

import functools
import io
import os

import numpy as np

import place

LIMON_STATION = {"id": "LIC", "name": "LIMON", "km_away": 0}     # Limon Municipal Airport
YEARS = (2021, 2025)            # five full years, so one odd year doesn't decide it
CROSSWIND_LIMIT_KT = 20         # see ASSUMPTION above
MIN_REPORTS = 30_000            # about 70% of the hours in five years; a station with fewer is skipped
STATIONS_TO_TRY = 5
EARTH_RADIUS_KM = 6371
ARCHIVE_URL = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={station}"
               "&data=drct&data=sknt&year1={y1}&month1=1&day1=1&year2={y2}&month2=1&day2=1"
               "&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3")
STATIONS_URL = "https://mesonet.agron.iastate.edu/sites/networks.php?network=_ALL_&format=csv&nohtml=on"


def cached_text(name, url):
    """The text behind a web address, downloaded once and kept in the cache folder."""
    path = os.path.join(place.SHARED_CACHE, name)
    if not os.path.exists(path):
        import requests
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        os.makedirs(place.SHARED_CACHE, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(r.text)
    with open(path, encoding="utf-8") as f:
        return f.read()


def nearest_stations(stations, lat, lon, how_many=STATIONS_TO_TRY):
    """
    The airport stations closest to a place that were open for all of YEARS, nearest first:
    [{"id", "name", "km_away"}, ...]. `stations` is the archive's list of every station it has.
    """
    airports = stations["iem_network"].str.fullmatch(r"[A-Z]{2}_ASOS", na=False)     # e.g. CO_ASOS
    open_throughout = (stations["begints"] < f"{YEARS[0]}-01-02") & stations["endts"].isna()
    s = stations[airports & open_throughout]
    north = np.radians(s["lat"] - lat)
    east = np.radians(s["lon"] - lon) * np.cos(np.radians(lat))
    s = s.assign(km=np.hypot(north, east) * EARTH_RADIUS_KM).nsmallest(how_many, "km")
    return [{"id": r.stid, "name": r.station_name, "km_away": round(r.km)} for r in s.itertuples()]


def station():
    """The weather station that stands for the current place."""
    return LIMON_STATION if place.CENTER is None else station_near(*place.CENTER)


@functools.lru_cache
def station_near(lat, lon):
    """The nearest weather station with enough reports."""
    import pandas as pd
    stations = pd.read_csv(io.StringIO(cached_text("stations.csv", STATIONS_URL)), dtype={"stid": str})
    for candidate in nearest_stations(stations, lat, lon):
        reports = len(station_winds(candidate["id"])[1])
        if reports >= MIN_REPORTS:
            print(f"Winds from {candidate['name']} ({candidate['id']}), {candidate['km_away']} km away")
            return candidate
        print(f"Skipping the {candidate['name']} weather station: only {reports:,} reports")
    raise LookupError("no nearby airport has enough wind reports")


def station_winds(station_id):
    """One station's hourly (direction, speed) as two arrays; direction is NaN for calm or variable winds."""
    import pandas as pd
    url = ARCHIVE_URL.format(station=station_id, y1=YEARS[0], y2=YEARS[1] + 1)
    text = cached_text(f"wind_{station_id}_{YEARS[0]}_{YEARS[1]}.csv", url)
    df = pd.read_csv(io.StringIO(text), na_values="M").dropna(subset=["sknt"])
    return df["drct"].to_numpy(float), df["sknt"].to_numpy(float)


def load_winds():
    return station_winds(station()["id"])


def coverage_pct(heading_deg, direction, speed, limit_kt=CROSSWIND_LIMIT_KT):
    """
    Share of hours (%) with the crosswind on a runway pointing heading_deg (true) within limit_kt.
    Calm hours count as covered. Hours with wind but no direction ("variable") count as full
    crosswind, the cautious choice, since the wind could be from any side.
    """
    angle = np.radians(direction - heading_deg)
    crosswind = np.where(np.isnan(direction), speed, speed * np.abs(np.sin(angle)))
    return float(np.mean((speed == 0) | (crosswind <= limit_kt)) * 100)
