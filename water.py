"""
Water check: is the strip in FEMA's flood zone, or on a mapped wetland?
(Run order: after airspace.py. Needs the internet the first time.)

WHY
  The soil check sees soil that floods; FEMA's flood maps are the official line that lenders, insurers
  and county permits go by. Filling a wetland needs a federal permit (Clean Water Act, section 404),
  which can take a year or rule a site out.

WHAT IT DOES
  Adds two columns to windrunner_candidates.csv:
    flood_check  "outside", "in flood zone AE" (the zones of FEMA's 1%-a-year flood area that the strip
                 touches), "not studied" (FEMA zone D), or "not mapped" (no FEMA map here yet)
    wetlands     the kinds of wetland the strip touches, e.g. "Freshwater Emergent Wetland", or "none mapped"
  The wetland map also lists ponds and ditches, so a "Riverine" or "Freshwater Pond" can be a stock pond
  or a drainage ditch that a person would rule on.

Data: FEMA National Flood Hazard Layer and US Fish and Wildlife Service National Wetlands Inventory
(both public). Free, no key.
Run:
  python water.py
"""

import map_service

FLOOD_URL = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28"
WETLANDS_URL = "https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0"
NOT_STUDIED_ZONE = "D"          # FEMA's zone for areas whose flood risk wasn't studied
WATER_COLUMNS = ["flood_check", "wetlands"]


def look_up(site, to_lonlat):
    """FEMA's flood zones and the mapped wetlands under one strip."""
    strip = map_service.strip(site, to_lonlat)
    return {"zones": map_service.features_under(FLOOD_URL, "FLD_ZONE,SFHA_TF", "flood_zones", *strip),
            "wetlands": map_service.features_under(WETLANDS_URL, "WETLAND_TYPE", "wetlands", *strip)}


def flood_verdict(zones):
    """The flood_check for a strip, from the FEMA zones under it."""
    if not zones:
        return "not mapped"
    high_risk = sorted({z["FLD_ZONE"] for z in zones if z["SFHA_TF"] == "T"})
    if high_risk:
        return "in flood zone " + ", ".join(high_risk)
    if any(z["FLD_ZONE"] == NOT_STUDIED_ZONE for z in zones):
        return "not studied"
    return "outside"


def summarize(found):
    """The WATER_COLUMNS for one strip, from what look_up found."""
    kinds = sorted({w["WETLAND_TYPE"] for w in found["wetlands"]})
    return {"flood_check": flood_verdict(found["zones"]), "wetlands": ", ".join(kinds) or "none mapped"}


def check_sites(sites):
    """The WATER_COLUMNS for each site (a list of dicts with x, y, angle_deg, strip_length_m)."""
    return [summarize(found) for found in map_service.each_site(look_up, sites)]


def main():
    """Add the water columns to the screen's table (replacing them if they're already there)."""
    map_service.add_columns(WATER_COLUMNS, check_sites, "FEMA and wetlands")


if __name__ == "__main__":
    main()
