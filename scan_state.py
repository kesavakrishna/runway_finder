"""
Scan a whole state for airstrip sites, instead of one area at a time.

  python scan_state.py CO          # two-letter state code
  python scan_state.py CO --check 40
  python scan_state.py CO KS TX    # several states as one region, with one list and one map
  python scan_state.py CO KS TX --per-state 20     # also check the best 20 of each state, not just the flattest
  python scan_state.py CO KS TX --recheck          # only the checks a saved scan is missing (no map rescan)
  python scan_state.py CO KS TX --photos 10        # also look for tracks on the 10 most buildable sites' photos

WHY IT'S FAST ENOUGH
  A site must be within 10 km of a wind turbine, so most of a state never needs downloading. The scan lays
  Limon-sized areas over the turbines only, and runs the same screen on each, 4 at a time. Every turbine's
  whole 10 km surroundings fit on one of the maps, so no site is lost at an edge between two of them.

WHAT IT DOES
  1. cover()    picks the areas from the turbine database (nothing is downloaded yet)
  2. scan_area  runs the normal screen (windrunner_strip_finder.py) on each area
  3. merge()    puts the sites in one list, flattest first, at least 5 km apart
  4. the ground, soil, road, land, airspace and water checks on the best ones (--check, 40 by default)
  5. rank_buildable() numbers the checked sites by how hard their problems are to fix (COST)
  6. with --photos, the best sites' aerial photos are searched for unmapped tracks, ditches and fence lines
Maps are cached in places/, so a second run takes a few minutes, and a stopped run carries on where it was.

Outputs: scans/<state>_sites.csv (with "problems" and "build_rank") and scans/<state>_sites.png

LIMITS
  An area that fails twice (no internet) is listed, not hidden: run it again to fill it in. A check that fails
  (a busy server) is listed too: --recheck fills it in without scanning the maps again.
  "In the state" means near one of the state's turbines, so a site can lie just over the border.
"""

import argparse
import contextlib
import glob
import io
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

import place
import windrunner_strip_finder as w

OUT_DIR = "scans"
AT_ONCE = 4                         # areas processed at the same time; each needs about 1 GB of memory
SITES_PER_AREA = 100                # more than fit in one area, so nothing is cut off before merging
SITES_CHECKED = 40
MOST_BUILDABLE = 10                 # numbered on the map
LABEL_SPACING_KM = 100              # numbered sites closer than this share one label, so labels don't overlap
TRIES = 2
EDGE_KM = w.MAX_DIST_TO_TURBINE_M / 1000 + 1.5      # a turbine's surroundings, plus half a strip
CORE_W_KM = place.BOX_WIDTH_KM - 2 * EDGE_KM        # turbines inside this middle part have all of that on the map
CORE_H_KM = place.BOX_HEIGHT_KM - 2 * EDGE_KM
CHECK_COLUMNS = ["ground_p95_slope_pct", "ground_earthwork_m3", "ground_check", "soil_main", "soil_wet_pct",
                 "soil_unsurveyed_pct", "soil_check", "soil_weak_pct", "soil_strength", "soil_aashto", "soil_subgrade",
                 "roads_crossing", "road_check", "land_managers", "land_check", "airspace_notes", "airspace_check",
                 "flood_check", "wetlands"]
# What each check says when it found nothing wrong. Anything else counts as a problem. Soil strength is judged
# by the subgrade (clay is the problem), not by the unpaved-road rating, which flags most soils and tells them
# apart less. The photo check is optional, so a site nobody looked at isn't marked down.
GOOD = {"ground_check": {"flat"}, "soil_check": {"dry"}, "soil_subgrade": {"good", "fair"},
        "road_check": {"no mapped road"}, "airspace_check": {"clear"}, "flood_check": {"outside"},
        "wetlands": {"none mapped"}, "photo_check": {"nothing seen", "no data"}}
# How hard each problem is to fix, roughly: 1 is days of work (a thicker gravel base on clay), 3 can end the
# site (rough ground means earthwork; building on a wetland needs a federal permit). Easy to change.
COST = {"ground_check": 3, "soil_check": 2, "soil_subgrade": 1, "road_check": 2, "airspace_check": 2,
        "flood_check": 2, "wetlands": 3, "photo_check": 1}    # a line on the photo: often a track, easy to move
# Nobody could check: less ready than a pass, but not a known problem either.
UNKNOWN = {"no data", "unsurveyed", "not mapped", "not studied"}
UNKNOWN_COST = 1


# ============================================================================= WHICH AREAS TO LOAD
def state_turbines(states):
    """Longitude, latitude and state of every turbine in the states (a list of codes), from the USGS CSV."""
    import pandas as pd
    files = sorted(glob.glob("uswtdb*.csv"))
    if not files:
        raise SystemExit("Scanning a state needs the USGS turbine CSV (see README.md, step 1).")
    df = pd.read_csv(files[-1], usecols=["xlong", "ylat", "t_state"])
    missing = sorted(set(states) - set(df["t_state"]))
    if missing:
        raise SystemExit(f"No wind turbines in {', '.join(missing)}; use two-letter state codes, like CO.")
    df = df[df["t_state"].isin(states)]
    return df["xlong"].to_numpy(float), df["ylat"].to_numpy(float), df["t_state"].to_numpy(str)


def cover(lon, lat):
    """
    Centers (lat, lon) of areas that together hold every turbine in their middle part. Greedy: start from the
    westernmost turbine not covered yet, and slide the area north-south to where it covers the most others.
    """
    core_h = CORE_H_KM / place.KM_PER_DEGREE
    left = np.ones(len(lon), dtype=bool)
    centers = []
    while left.any():
        first = np.flatnonzero(left)[np.argmin(lon[left])]
        km_per_lon = place.KM_PER_DEGREE * np.cos(np.radians(abs(lat[first]) + core_h))     # the narrowest it gets
        core_w = CORE_W_KM / km_per_lon
        in_column = left & (lon <= lon[first] + core_w)
        bottoms = [b for b in lat[in_column] if b <= lat[first] <= b + core_h]
        bottom = max(bottoms, key=lambda b: (in_column & (lat >= b) & (lat <= b + core_h)).sum())
        left &= ~(in_column & (lat >= bottom) & (lat <= bottom + core_h))
        centers.append((round(float(bottom + core_h / 2), 3), round(float(lon[first] + core_w / 2), 3)))
    return centers


# ============================================================================= ONE AREA (in its own process)
def scan_area(center):
    """The screen's sites for one area, with longitude and latitude, and what it had to go without."""
    from pyproj import Transformer
    place.use(center)
    with contextlib.redirect_stdout(io.StringIO()):          # 4 areas talking at once can't be read
        prep = w.prepare()
        if prep["turbines"] is None:
            raise OSError("the turbine list could not be read")
        sites, _, _ = w.run(prep, {"top_n": SITES_PER_AREA})
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    for s in sites:
        s["lon"], s["lat"] = to_lonlat.transform(s["x"], s["y"])
        s["area_lat"], s["area_lon"] = center
    return sites, [name for name in ("wet", "winds", "obstacles") if prep[name] is None]


def check_area(job):
    """All the checks of one area's chosen sites: {rank: the CHECK_COLUMNS}."""
    import airspace
    import ground_check as gc
    import land
    import roads
    import soil
    import water
    from pyproj import Transformer
    center, sites = job
    place.use(center)
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    result = {}
    found = zip(*(check.check_sites(sites) for check in (soil, roads, land, airspace, water)))
    for s, columns in zip(sites, found):
        m = gc.site_flatness(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat)
        ground = {"ground_p95_slope_pct": m["p95_slope_pct"], "ground_earthwork_m3": m["earthwork_m3"]} if m else {}
        result[s["rank"]] = {**ground, "ground_check": gc.verdict(m)}
        for c in columns:
            result[s["rank"]].update(c)
    return result


def run_areas(function, jobs):
    """function(job) for every job, 4 at a time, with a second try. Returns ({job number: result}, [failures])."""
    done, failed, start = {}, [], time.time()
    todo = {n: 1 for n in range(len(jobs))}
    with ProcessPoolExecutor(AT_ONCE) as pool:
        running = {pool.submit(function, jobs[n]): n for n in todo}
        while running:
            future = next(as_completed(running))
            n = running.pop(future)
            try:
                done[n] = future.result()
                print(f"  {len(done)}/{len(jobs)} done ({time.time() - start:.0f} s)", flush=True)
            except Exception as e:  # usually the internet; a broken area mustn't stop the other 40
                todo[n] += 1
                if todo[n] > TRIES:
                    failed.append((n, f"{type(e).__name__}: {str(e)[:100]}"))
                else:
                    running[pool.submit(function, jobs[n])] = n
    return done, failed


def scan(centers):
    """scan_area() for every center, going back to those that had to go without soil or wind data."""
    done, failed = run_areas(scan_area, centers)
    incomplete = [n for n, (_, missing) in done.items() if missing]
    if incomplete:                  # the free services refuse some requests when many come at once
        print(f"Trying {len(incomplete)} incomplete area(s) again ...")
        again, _ = run_areas(scan_area, [centers[n] for n in incomplete])
        done.update({incomplete[i]: result for i, result in again.items()})
    return done, failed


# ============================================================================= ONE LIST FOR THE STATE
def km_between(lon, lat, lons, lats):
    """Distance from one point to many, in km. Areas can have different map projections, so it uses the globe."""
    from pyproj import Geod
    lons, lats = np.asarray(lons, dtype=float), np.asarray(lats, dtype=float)
    return Geod(ellps="WGS84").inv(np.full(len(lons), lon), np.full(len(lons), lat), lons, lats)[2] / 1000


def merge(sites, lon, lat, state, min_km=w.MIN_SEPARATION_M / 1000):
    """
    One list, flattest first, at least min_km apart (the areas overlap, so many sites come up twice).
    lon, lat and state are the region's turbines: sites near only a neighboring state's turbines are dropped,
    and each site gets the state of its nearest turbine.
    """
    kept = []
    for s in sorted(sites, key=lambda s: s["mean_slope_pct"]):
        if kept and km_between(s["lon"], s["lat"], [k["lon"] for k in kept], [k["lat"] for k in kept]).min() < min_km:
            continue
        # Measured again, exactly: an area's map is made of 30 m squares and can miss a turbine just outside it.
        km = km_between(s["lon"], s["lat"], lon, lat)
        nearest_m = round(km.min() * 1000)
        if not w.MIN_TURBINE_CLEARANCE_M <= nearest_m <= w.MAX_DIST_TO_TURBINE_M:
            continue
        kept.append({**s, "rank": len(kept) + 1, "state": state[km.argmin()], "nearest_turbine_m": nearest_m})
    return kept


def to_check(sites, how_many, per_state=0):
    """The flattest how_many sites, plus the flattest per_state of each state, so every state is compared."""
    chosen = sites[:how_many]
    for st in dict.fromkeys(s["state"] for s in sites):
        chosen += [s for s in sites if s["state"] == st][:per_state]
    return list({s["rank"]: s for s in chosen}.values())          # each site once


def by_area(sites):
    """The sites grouped by the area they were found in: {(lat, lon) of its center: [sites]}."""
    groups = {}
    for s in sites:
        groups.setdefault((s["area_lat"], s["area_lon"]), []).append(s)
    return groups


def check_best(sites, how_many, per_state=0):
    """Add all the checks to the sites to_check picks that don't have them yet. Returns the failures."""
    todo = [s for s in to_check(sites, how_many, per_state) if s.get("ground_check") is None]
    print(f"Checking {len(todo)} sites ...")
    done, failed = run_areas(check_area, list(by_area(todo).items()))
    found = {rank: columns for result in done.values() for rank, columns in result.items()}
    for s in sites:
        s.update({c: s.get(c) for c in CHECK_COLUMNS} | found.get(s["rank"], {}))
    return failed


def photo_check_best(sites, how_many):
    """Look for a track, ditch or fence line across the strip in the photos of the how_many most buildable sites."""
    import photo_check
    best = sorted((s for s in sites if s["build_rank"]), key=lambda s: s["build_rank"])[:how_many]
    print(f"Looking at the aerial photos of {len(best)} sites ...")
    for center, area_sites in by_area(best).items():
        place.use(center)                       # the photos are cached in that area's folder
        for s, found in zip(area_sites, photo_check.line_check(area_sites)):
            s.update(found)


def problems(site):
    """What the checks found wrong with a checked site, e.g. ["soil_subgrade: poor", "road_check: road crosses"]."""
    ran = {column: good for column, good in GOOD.items() if site.get(column) is not None}   # photos are optional
    return [f"{column}: {site[column]}" for column, good in ran.items() if site[column] not in good]


def cost(site):
    """How hard the checked site's problems are to fix, added up (COST, or UNKNOWN_COST for a check with no data)."""
    found = [p.split(": ", 1) for p in problems(site)]
    return sum(UNKNOWN_COST if verdict in UNKNOWN else COST[column] for column, verdict in found)


def rank_buildable(sites):
    """Number the checked sites 1, 2, ... by how hard their problems are to fix, then by the screen's rank."""
    checked = [s for s in sites if s["ground_check"] is not None]
    for s in sites:
        s["problems"] = "; ".join(problems(s)) if s in checked else None
        s["problem_cost"] = cost(s) if s in checked else None
        s["build_rank"] = None
    for n, s in enumerate(sorted(checked, key=lambda s: (s["problem_cost"], s["rank"])), 1):
        s["build_rank"] = n


def save_map(sites, lon, lat, state, path):
    """Every turbine and site in the state, with the most buildable checked sites numbered."""
    import matplotlib.pyplot as plt
    best = sorted((s for s in sites if s["build_rank"] and s["build_rank"] <= MOST_BUILDABLE),
                  key=lambda s: s["build_rank"])
    others = [s for s in sites if s not in best]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.scatter(lon, lat, s=3, c="0.7", label=f"{len(lon):,} turbines")
    ax.scatter([s["lon"] for s in others], [s["lat"] for s in others], s=22, facecolors="none",
               edgecolors="tab:blue", label=f"{len(others)} other sites")
    ax.scatter([s["lon"] for s in best], [s["lat"] for s in best], s=34, c="tab:red",
               label=f"the {len(best)} with the fewest problems in the checks, numbered")
    labels = []                     # [lon, lat, [numbers]], one per cluster of numbered sites
    for s in best:
        near = [k for k in labels if km_between(s["lon"], s["lat"], [k[0]], [k[1]])[0] < LABEL_SPACING_KM]
        if near:
            near[0][2].append(s["build_rank"])
        else:
            labels.append([s["lon"], s["lat"], [s["build_rank"]]])
    for x, y, numbers in labels:
        ax.annotate(", ".join(map(str, numbers)), (x, y), xytext=(6, 4), textcoords="offset points", fontweight="bold")
    ax.set_aspect(1 / np.cos(np.radians(float(np.mean(lat)))))
    ax.set_title(f"Airstrip sites near wind farms: {state}")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1))
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def scan_region(lon, lat, state, region):
    """Every site near the region's turbines, in one list (steps 1 to 3). Says which areas couldn't be scanned."""
    centers = cover(lon, lat)
    print(f"{region}: {len(lon):,} turbines, covered by {len(centers)} areas")
    done, failed = scan(centers)
    for n, why in failed:
        print(f"  NOT SCANNED: the area around {centers[n]} ({why})")
    for n, (_, missing) in done.items():
        if missing:
            print(f"  searched without {' and '.join(missing)}: the area around {centers[n]}")
    sites = merge([s for found, _ in done.values() for s in found], lon, lat, state)
    if not sites:
        raise SystemExit("No site passed every rule." if not failed else f"Nothing to save; failures: {failed}")
    print(f"{len(sites)} sites.")
    return sites


def saved_sites(csv):
    """The sites of an earlier scan, with the checks they already have, so a recheck only asks for what's missing."""
    import pandas as pd
    if not os.path.exists(csv):
        raise SystemExit(f"No earlier scan at {csv}: run it without --recheck first.")
    df = pd.read_csv(csv)
    return df.astype(object).where(df.notna(), None).to_dict("records")


def main():
    import pandas as pd
    ap = argparse.ArgumentParser()
    ap.add_argument("states", type=str.upper, nargs="+", help="two-letter state codes, like CO KS")
    ap.add_argument("--check", type=int, default=SITES_CHECKED, help="how many of the best sites to check")
    ap.add_argument("--per-state", type=int, default=0, help="also check this many of the best in each state")
    ap.add_argument("--recheck", action="store_true", help="reuse the saved scan; only run the missing checks")
    ap.add_argument("--photos", type=int, default=0, help="look for tracks on this many of the best sites' photos")
    args = ap.parse_args()
    region = "-".join(args.states)
    out = os.path.join(OUT_DIR, f"{region}_sites")
    lon, lat, state = state_turbines(args.states)
    sites = saved_sites(out + ".csv") if args.recheck else scan_region(lon, lat, state, region)
    unchecked = check_best(sites, args.check, args.per_state)
    rank_buildable(sites)
    if args.photos:
        photo_check_best(sites, args.photos)
        rank_buildable(sites)

    os.makedirs(OUT_DIR, exist_ok=True)
    pd.DataFrame(sites).to_csv(out + ".csv", index=False)
    save_map(sites, lon, lat, region, out + ".png")
    clean = sum(s["problems"] == "" for s in sites)
    print(f"Saved {out}.csv and .png: {len(sites)} sites, {clean} of the checked ones with no problems found")
    for _, why in unchecked:
        print(f"  a check failed: {why}  (run again with --recheck to fill it in)")


if __name__ == "__main__":
    main()
