"""
Wind coverage: how much of the time a runway pointing a given way would have an acceptable crosswind.
(Used by windrunner_strip_finder.py to give each site a wind_coverage_pct, which verifies REQ-010.)

THE IDEA
  An aircraft can land with only so much wind blowing across the runway. For each hour of five years
  of real observations from Limon's airport weather station (LIC, inside the study area), the crosswind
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

import io
import os

import numpy as np

STATION = "LIC"                 # Limon Municipal Airport's weather station
YEARS = (2021, 2025)            # five full years, so one odd year doesn't decide it
CROSSWIND_LIMIT_KT = 20         # see ASSUMPTION above
CACHE = os.path.join("validation_cache", f"wind_{STATION}_{YEARS[0]}_{YEARS[1]}.csv")
ARCHIVE_URL = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={station}"
               "&data=drct&data=sknt&year1={y1}&month1=1&day1=1&year2={y2}&month2=1&day2=1"
               "&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3")


def load_winds():
    """Hourly (direction, speed) as two arrays; direction is NaN for calm or variable winds."""
    import pandas as pd
    if not os.path.exists(CACHE):
        import requests
        url = ARCHIVE_URL.format(station=STATION, y1=YEARS[0], y2=YEARS[1] + 1)
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            f.write(r.text)
    with open(CACHE, encoding="utf-8") as f:
        df = pd.read_csv(io.StringIO(f.read()), na_values="M").dropna(subset=["sknt"])
    return df["drct"].to_numpy(float), df["sknt"].to_numpy(float)


def coverage_pct(heading_deg, direction, speed, limit_kt=CROSSWIND_LIMIT_KT):
    """
    Share of hours (%) with the crosswind on a runway pointing heading_deg (true) within limit_kt.
    Calm hours count as covered. Hours with wind but no direction ("variable") count as full
    crosswind, the cautious choice, since the wind could be from any side.
    """
    angle = np.radians(direction - heading_deg)
    crosswind = np.where(np.isnan(direction), speed, speed * np.abs(np.sin(angle)))
    return float(np.mean((speed == 0) | (crosswind <= limit_kt)) * 100)
