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

import map_service
import place

PADUS_URL = "https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/Manager_Name/FeatureServer/0"
PADUS_TIMEOUT_S = 60
LAND_COLUMNS = ["land_managers", "land_check"]
KINDS = {"FED": "federal", "STAT": "state", "TRIB": "tribal", "LOC": "local government", "DIST": "local government",
         "NGO": "nonprofit", "PVT": "private easement", "JNT": "joint", "UNK": "unknown manager"}


def areas_under(site, to_lonlat):
    """The PAD-US areas the strip overlaps: [{"Mang_Type": "STAT", "Mang_Name": "SLB", ...}, ...], cached."""
    return map_service.features_under(PADUS_URL, "Mang_Type,Mang_Name,Unit_Nm", "land",
                                      *map_service.strip(site, to_lonlat))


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
    names = manager_names()
    return [summarize(areas, names) for areas in map_service.each_site(areas_under, sites)]


def main():
    """Add the land columns to the screen's table (replacing them if they're already there)."""
    map_service.add_columns(LAND_COLUMNS, check_sites, "PAD-US")


if __name__ == "__main__":
    main()
