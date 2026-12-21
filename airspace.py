"""
Airspace check: is the strip near an airport, or under airspace that reaches down to the ground?
(Run order: after land.py. Needs the internet the first time.)

WHY
  A new strip near an airport shares its traffic pattern, and one under controlled or military airspace
  needs the FAA's or the military's agreement before anyone flies there. Either can stop a site outright.

WHAT IT DOES
  Asks the FAA's public airspace data three things about each strip, and adds two columns to
  windrunner_candidates.csv:
    airspace_notes  what was found, e.g. "LIC Limon Muni; class D: PUEBLO CLASS D"
    airspace_check  "clear", or one or more of "near an airport", "controlled airspace", "special use airspace"
  Almost all of the US lies under some airspace that starts 700 or 1,200 ft up. Only airspace that
  reaches the ground (or, for military areas, starts below a traffic pattern) counts here.

Data: FAA Aeronautical Data Delivery Service (public), through Esri's web service. Free, no key.
Run:
  python airspace.py
"""

import map_service

FAA = "https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/ArcGIS/rest/services/"
AIRPORTS_URL = FAA + "US_Airport/FeatureServer/0"
CLASS_URL = FAA + "Class_Airspace/FeatureServer/0"
SPECIAL_URL = FAA + "Special_Use_Airspace/FeatureServer/0"
NEAR_AIRPORT_M = 8000       # about 5 miles: an airport's traffic pattern and straight-in approaches reach this far
LOW_FLOOR_FT = 1500         # a traffic pattern flies about 1,000 ft up, so airspace starting below this covers it
OPEN_AIRPORTS = "OPERSTATUS <> 'CLOSED'"
GROUND_LEVEL_CLASSES = "LOWER_VAL = 0 AND CLASS IN ('B', 'C', 'D', 'E')"
# shortcut: only floors given above ground ("SFC") are compared; floors above sea level would need the ground height
LOW_SPECIAL = f"LOWER_CODE = 'SFC' AND LOWER_VAL < {LOW_FLOOR_FT}"
AIRSPACE_COLUMNS = ["airspace_notes", "airspace_check"]
SPECIAL_KINDS = {"R": "restricted", "P": "prohibited", "MOA": "military operations area", "W": "warning area",
                 "A": "alert area", "D": "danger area"}


def look_up(site, to_lonlat):
    """The airports, ground-level airspace and low special use airspace at one strip."""
    strip = map_service.strip(site, to_lonlat)
    return {"airports": map_service.features_under(AIRPORTS_URL, "IDENT,NAME", "airports", *strip,
                                                   where=OPEN_AIRPORTS, distance_m=NEAR_AIRPORT_M),
            "controlled": map_service.features_under(CLASS_URL, "CLASS,NAME", "class_airspace", *strip,
                                                     where=GROUND_LEVEL_CLASSES),
            "special": map_service.features_under(SPECIAL_URL, "TYPE_CODE,NAME", "special_airspace", *strip,
                                                  where=LOW_SPECIAL)}


def summarize(found):
    """The AIRSPACE_COLUMNS for one strip, from what look_up found."""
    problems, notes = [], []
    if found["airports"]:
        problems.append("near an airport")
        notes += [f"{a['IDENT']} {a['NAME']}" for a in found["airports"]]
    if found["controlled"]:
        problems.append("controlled airspace")
        notes += [f"class {a['CLASS']}: {a['NAME']}" for a in found["controlled"]]
    if found["special"]:
        problems.append("special use airspace")
        notes += [f"{SPECIAL_KINDS.get(a['TYPE_CODE'], a['TYPE_CODE'])}: {a['NAME']}" for a in found["special"]]
    return {"airspace_notes": "; ".join(dict.fromkeys(notes)) or None,       # each note once, in order
            "airspace_check": ", ".join(problems) or "clear"}


def check_sites(sites):
    """The AIRSPACE_COLUMNS for each site (a list of dicts with x, y, angle_deg, strip_length_m)."""
    return [summarize(found) for found in map_service.each_site(look_up, sites)]


def main():
    """Add the airspace columns to the screen's table (replacing them if they're already there)."""
    map_service.add_columns(AIRSPACE_COLUMNS, check_sites, "FAA airspace")


if __name__ == "__main__":
    main()
