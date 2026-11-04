"""
WindRunner airstrip finder: a rough first-pass screen for places near a wind farm
where a ~1,830 m (6,000 ft) semi-prepared airstrip could fit.

Data (all free):
  - Copernicus DEM GLO-30 (Planetary Computer)   -> elevation, used to compute slope
  - ESA WorldCover 2021 (Planetary Computer)     -> land cover, rules out water, trees, buildings, wetlands
  - US Wind Turbine Database (USGS), optional    -> turbine locations and heights
    Download the CSV zip from https://energy.usgs.gov/uswtdb/data/ , unzip it, and put the .csv
    next to this script. The script uses any file named like uswtdb*.csv.

What it does, step by step:
  1. Search the Planetary Computer catalog for elevation and land-cover tiles covering the area.
  2. Load both onto the same 30 m grid in UTM (a projected system, so distances are in meters).
  3. Compute slope and mark pixels that are flat enough AND have suitable land cover.
  4. Slide a runway-shaped rectangle (1,830 m x 90 m) over that map at 12 orientations. Keep every
     spot where the whole rectangle lands on suitable pixels, and remember the orientation with the
     lowest average slope under it.
  5. Keep spots that are near the turbines but not right next to them.
  6. Pick the best runways one at a time: take the flattest remaining spot, check a simplified
     FAA Part 77-style approach surface off both ends against turbine heights, accept it if clear,
     then rule out everything within 5 km so the next pick is a genuinely different site.
  7. Save a map (PNG) and a ranked table (CSV).

This is a screening tool, not engineering. Real siting would also need: finer elevation data,
soil bearing strength, drainage and flood risk, land ownership, roads to the turbine pads,
prevailing winds (runways are aligned into the wind), airspace, the exact Part 77 surfaces, and
aircraft performance at this elevation (thin air in hot weather means a longer takeoff roll).

Install (on your laptop):
  pip install pystac-client planetary-computer odc-stac rioxarray numpy scipy matplotlib pyproj requests pandas
Run:
  python windrunner_strip_finder.py
"""

import glob

import numpy as np
from scipy import ndimage
from scipy.signal import fftconvolve

# ----------------------------------------------------------------------------- settings
# Area of interest: around Limon, Colorado (several wind farms). [min_lon, min_lat, max_lon, max_lat]
BBOX = [-103.95, 39.05, -103.35, 39.45]
UTM_CRS = "EPSG:32613"          # UTM zone 13N covers most of Colorado
RES_M = 30                      # grid resolution in meters (matches the 30 m DEM)

STRIP_LENGTH_M = 1830           # ~6,000 ft, WindRunner's stated runway length
STRIP_WIDTH_M = 90              # runway plus some margin
MAX_SLOPE_PCT = 1.5             # per-pixel "flat enough" limit. Large-aircraft runways are usually
                                # kept to roughly 1-1.5% grade, so 5% is far too steep for a runway.
ANGLES_DEG = range(0, 180, 15)  # runway orientations to try

# ESA WorldCover classes we treat as buildable for a dirt strip:
# 20 shrubland, 30 grassland, 40 cropland, 60 bare / sparse vegetation.
# Excluded: 10 trees, 50 built-up, 70 snow/ice, 80 water, 90 wetland, 95 mangroves, 100 moss/lichen.
SUITABLE_LANDCOVER = [20, 30, 40, 60]

MAX_DIST_TO_TURBINE_M = 10_000  # site should be within 10 km of the wind farm
MIN_TURBINE_CLEARANCE_M = 1_000 # ...but not right next to a turbine
TOP_N = 15                      # how many runway sites to report
MIN_SEPARATION_M = 5_000        # chosen sites must be at least this far apart

# Rough FAA Part 77-style approach surface off each runway end (approximate values, roughly
# like a non-precision instrument runway; check them against 14 CFR 77.19 before relying on them).
# The surface starts a little past the runway end, widens as it goes out, and rises at a fixed
# slope. Any turbine whose tip pokes through it is an obstruction.
PRIMARY_EXT_M = 61              # surface starts ~200 ft beyond the runway end
APPROACH_LEN_M = 3048           # ~10,000 ft long
APPROACH_INNER_W_M = 152        # ~500 ft wide at the start
APPROACH_OUTER_W_M = 1067       # ~3,500 ft wide at the far end
APPROACH_SLOPE = 34             # 34:1 -> rises 1 m for every 34 m outward
DEFAULT_TURBINE_HEIGHT_M = 150  # used when the database has no total height for a turbine

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"


# ----------------------------------------------------------------------------- data loading
def load_layers(bbox=BBOX, crs=UTM_CRS, res=RES_M):
    """Return (dem, landcover, xs, ys) on one shared UTM grid."""
    import planetary_computer
    import pystac_client
    from odc.stac import load as stac_load

    # sign_inplace adds short-lived access tokens so the data files can be read
    catalog = pystac_client.Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    dem_items = catalog.search(collections=["cop-dem-glo-30"], bbox=bbox).item_collection()
    lc_items = catalog.search(collections=["esa-worldcover"], bbox=bbox, datetime="2021").item_collection()
    print(f"Found {len(dem_items)} DEM tiles and {len(lc_items)} land-cover tiles")

    dem_ds = stac_load(dem_items, bands=["data"], bbox=bbox, crs=crs, resolution=res,
                       groupby="solar_day", resampling="bilinear")
    # like=dem_ds puts land cover on exactly the same pixels as the elevation grid
    lc_ds = stac_load(lc_items, bands=["map"], like=dem_ds,
                      groupby="solar_day", resampling="nearest")

    dem = dem_ds["data"].isel(time=0).values.astype("float64")
    landcover = lc_ds["map"].isel(time=0).values
    return dem, landcover, dem_ds["x"].values, dem_ds["y"].values


def load_turbines(bbox=BBOX, margin_deg=0.1):
    """
    Turbine lon, lat, total height (m) from the US Wind Turbine Database. Uses a local CSV
    (uswtdb*.csv next to the script) if present, otherwise tries the online API.
    Turbines slightly outside the area are kept too, since they can sit in an approach path.
    Returns None if nothing is available.
    """
    lo_x, lo_y, hi_x, hi_y = bbox[0] - margin_deg, bbox[1] - margin_deg, bbox[2] + margin_deg, bbox[3] + margin_deg
    files = sorted(glob.glob("uswtdb*.csv"))
    try:
        if files:
            import pandas as pd
            df = pd.read_csv(files[-1], usecols=["xlong", "ylat", "t_ttlh"])
            df = df[(df.xlong >= lo_x) & (df.xlong <= hi_x) & (df.ylat >= lo_y) & (df.ylat <= hi_y)]
            lon, lat, h = df.xlong.to_numpy(float), df.ylat.to_numpy(float), df.t_ttlh.to_numpy(float)
            source = files[-1]
        else:
            import requests
            url = "https://eersc.usgs.gov/api/uswtdb/v1/turbines"
            params = [("xlong", f"gte.{lo_x}"), ("xlong", f"lte.{hi_x}"),
                      ("ylat", f"gte.{lo_y}"), ("ylat", f"lte.{hi_y}")]
            r = requests.get(url, params=params, timeout=60)
            r.raise_for_status()
            rows = r.json()
            lon = np.array([t["xlong"] for t in rows], dtype=float)
            lat = np.array([t["ylat"] for t in rows], dtype=float)
            h = np.array([t.get("t_ttlh") or -1 for t in rows], dtype=float)
            source = "USGS API"
        # t_ttlh = total height to blade tip, in meters; missing values are blank or negative
        h = np.where(np.isfinite(h) & (h > 0), h, DEFAULT_TURBINE_HEIGHT_M)
        print(f"Loaded {len(lon)} turbines from {source}")
        return lon, lat, h
    except Exception as e:  # keep going without turbines
        print("Could not load turbines (continuing without them). Download the CSV from "
              "https://energy.usgs.gov/uswtdb/data/ and put it next to this script. Error:", e)
        return None


# ----------------------------------------------------------------------------- analysis
def slope_percent(dem, res=RES_M):
    """Slope as percent grade (rise / run * 100) from a DEM in meters."""
    dzdy, dzdx = np.gradient(dem, res)
    return np.hypot(dzdx, dzdy) * 100.0


def suitable_mask(slope_pct, landcover, max_slope=MAX_SLOPE_PCT, ok_classes=SUITABLE_LANDCOVER):
    """True where a pixel is flat enough and has buildable land cover."""
    return (slope_pct <= max_slope) & np.isin(landcover, ok_classes) & np.isfinite(slope_pct)


def strip_footprint(length_px, width_px, angle_deg):
    """Boolean rectangle of length x width pixels, rotated by angle_deg, centered in a square array."""
    half = int(np.ceil(length_px / 2)) + width_px
    yy, xx = np.mgrid[-half:half + 1, -half:half + 1]
    a = np.deg2rad(angle_deg)
    along = xx * np.cos(a) + yy * np.sin(a)        # distance along the runway axis
    across = -xx * np.sin(a) + yy * np.cos(a)      # distance across it
    return (np.abs(along) <= length_px / 2) & (np.abs(across) <= width_px / 2)


def find_strips(mask, slope_pct, length_m=STRIP_LENGTH_M, width_m=STRIP_WIDTH_M, res=RES_M, angles=ANGLES_DEG):
    """
    For every pixel, check whether a runway centered there (at any tried angle) lies entirely on
    suitable pixels, and record the average slope under it.

    Both are "sliding stamp" sums: lay the runway shape on the map, add up what's underneath, move
    one pixel, repeat. An FFT convolution computes that sum for every position at once, which is
    much faster than looping over ~2.5 million positions.

    Returns (fits_any_angle, best_angle_deg, best_mean_slope_pct).
    """
    length_px = length_m / res
    width_px = max(1, round(width_m / res))
    m = mask.astype("float32")
    s = np.where(np.isfinite(slope_pct), slope_pct, 100.0).astype("float32")
    fits_any = np.zeros(mask.shape, dtype=bool)
    best_angle = np.full(mask.shape, np.nan)
    best_slope = np.full(mask.shape, np.inf)
    for ang in angles:
        fp = strip_footprint(length_px, width_px, ang)
        k = fp[::-1, ::-1].astype("float32")
        counts = fftconvolve(m, k, mode="same")
        fits = counts >= fp.sum() - 0.5                       # every footprint pixel was suitable
        mean_slope = fftconvolve(s, k, mode="same") / fp.sum()
        better = fits & (mean_slope < best_slope)             # keep the flattest orientation
        best_angle[better] = ang
        best_slope[better] = mean_slope[better]
        fits_any |= fits
    # a runway can't hang off the edge of the map
    edge = int(np.ceil(length_px / 2)) + width_px
    for arr, val in ((fits_any, False), (best_slope, np.inf)):
        arr[:edge, :] = arr[-edge:, :] = val
        arr[:, :edge] = arr[:, -edge:] = val
    return fits_any, best_angle, best_slope


def sample_grid(grid, xs, ys, x, y):
    """Value of a grid at map coordinates (nearest pixel), clipped to the grid edges."""
    c = int(np.clip(round((x - xs[0]) / (xs[1] - xs[0])), 0, len(xs) - 1))
    r = int(np.clip(round((y - ys[0]) / (ys[1] - ys[0])), 0, len(ys) - 1))
    return float(grid[r, c])


def runway_ends(x, y, angle_deg, length_m=STRIP_LENGTH_M):
    """Map coordinates of both runway ends, plus the unit vector along the runway.
    The angle is measured in grid terms (columns right, rows down), so on the map the
    direction is (cos a, -sin a), because northing decreases as row number increases."""
    a = np.deg2rad(angle_deg)
    u = np.array([np.cos(a), -np.sin(a)])
    half = length_m / 2
    return np.array([x, y]) + half * u, np.array([x, y]) - half * u, u


def runway_heading(angle_deg):
    """True heading of the runway (0-180) and an approximate runway name like '09/27'.
    Real runway numbers use magnetic headings, which differ by a few degrees in Colorado."""
    heading = (90 + angle_deg) % 180            # map direction (cos a, -sin a) as a compass bearing
    n1 = int(round(heading / 10)) % 36 or 36
    n2 = (n1 + 18 - 1) % 36 + 1
    a, b = sorted((n1, n2))
    return heading, f"{a:02d}/{b:02d}"


def approach_penetrations(x, y, angle_deg, dem, xs, ys, turbines, length_m=STRIP_LENGTH_M):
    """
    Count turbines that poke through a simplified Part 77-style approach surface off either
    runway end, or that sit right beside the runway. turbines = (tx, ty, height_m).
    """
    tx, ty, th = turbines
    end_a, end_b, u = runway_ends(x, y, angle_deg, length_m)
    perp = np.array([-u[1], u[0]])
    rel_c = np.stack([tx - x, ty - y], axis=1)
    along_c, side_c = rel_c @ u, rel_c @ perp
    # 1) beside the runway itself (inside its primary surface footprint)
    hits = (np.abs(along_c) <= length_m / 2 + PRIMARY_EXT_M) & (np.abs(side_c) <= APPROACH_INNER_W_M / 2)
    # 2) under the approach surface off each end, but taller than the surface allows
    t_top = np.array([sample_grid(dem, xs, ys, a, b) for a, b in zip(tx, ty)]) + th
    for end, outward in ((end_a, u), (end_b, -u)):
        rel = np.stack([tx - end[0], ty - end[1]], axis=1)
        s = rel @ outward - PRIMARY_EXT_M                         # distance out along the surface
        d = np.abs(rel @ perp)                                     # sideways offset from centerline
        half_w = (APPROACH_INNER_W_M + (APPROACH_OUTER_W_M - APPROACH_INNER_W_M) * s / APPROACH_LEN_M) / 2
        inside = (s >= 0) & (s <= APPROACH_LEN_M) & (d <= half_w)
        surface_top = sample_grid(dem, xs, ys, end[0], end[1]) + np.clip(s, 0, None) / APPROACH_SLOPE
        hits |= inside & (t_top > surface_top)
    return int(hits.sum())


def turbine_distance_grid(turbines, xs, ys, shape, res=RES_M):
    """Distance in meters from every pixel to the nearest turbine inside the grid."""
    tx, ty, _ = turbines
    c = np.round((tx - xs[0]) / (xs[1] - xs[0])).astype(int)
    r = np.round((ty - ys[0]) / (ys[1] - ys[0])).astype(int)
    ok = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1])
    if not ok.any():
        return None
    marks = np.zeros(shape, dtype=bool)
    marks[r[ok], c[ok]] = True
    return ndimage.distance_transform_edt(~marks) * res


def select_sites(fits, best_angle, best_slope, xs, ys, dem, turbines=None, top_n=TOP_N,
                 min_sep=MIN_SEPARATION_M, max_dist=MAX_DIST_TO_TURBINE_M,
                 min_clear=MIN_TURBINE_CLEARANCE_M, res=RES_M, max_tries=20_000, length_m=STRIP_LENGTH_M):
    """
    Choose up to top_n distinct runway sites, best first. Repeatedly take the flattest remaining
    spot; if a turbine blocks its approach, skip it and try the next; otherwise accept it and
    rule out everything within min_sep so overlapping copies of the same site aren't reported.
    """
    score = np.where(fits, best_slope, np.inf).astype("float64")
    dist = None
    if turbines is not None and len(turbines[0]):
        dist = turbine_distance_grid(turbines, xs, ys, fits.shape, res)
        if dist is not None:
            score[(dist < min_clear) | (dist > max_dist)] = np.inf

    def rule_out(r, c, radius_m):
        rad = int(np.ceil(radius_m / res))
        r0, r1 = max(0, r - rad), min(score.shape[0], r + rad + 1)
        c0, c1 = max(0, c - rad), min(score.shape[1], c + rad + 1)
        yy, xx = np.ogrid[r0 - r:r1 - r, c0 - c:c1 - c]
        score[r0:r1, c0:c1][yy ** 2 + xx ** 2 <= rad ** 2] = np.inf

    sites, tries, skipped = [], 0, 0
    while len(sites) < top_n and tries < max_tries:
        i = int(np.argmin(score))
        if not np.isfinite(score.flat[i]):
            break
        tries += 1
        r, c = np.unravel_index(i, score.shape)
        x, y, ang = float(xs[c]), float(ys[r]), float(best_angle[r, c])
        pen = approach_penetrations(x, y, ang, dem, xs, ys, turbines, length_m) if turbines is not None else None
        if pen:                                      # blocked approach: try nearby spots instead
            skipped += 1
            rule_out(r, c, 3 * res)
            continue
        end_a, end_b, _ = runway_ends(x, y, ang, length_m)
        ea, eb = sample_grid(dem, xs, ys, *end_a), sample_grid(dem, xs, ys, *end_b)
        heading, name = runway_heading(ang)
        sites.append({
            "rank": len(sites) + 1, "x": x, "y": y, "angle_deg": ang,
            "true_heading_deg": heading, "approx_runway": name,
            "mean_slope_pct": round(max(0.0, float(best_slope[r, c])), 3),   # max() hides tiny FFT rounding noise
            "end_to_end_grade_pct": round(abs(ea - eb) / length_m * 100, 3),
            "strip_length_m": length_m,
            "elevation_m": round((ea + eb) / 2, 1),
            "nearest_turbine_m": None if dist is None else round(float(dist[r, c])),
            "part77_penetrations": pen,
        })
        rule_out(r, c, min_sep)
    print(f"Chose {len(sites)} sites ({skipped} spots skipped for blocked approaches)")
    return sites, skipped


# ----------------------------------------------------------------------------- output
def hillshade(dem, res=RES_M, azimuth=315, altitude=45):
    dzdy, dzdx = np.gradient(dem, res)
    slope = np.arctan(np.hypot(dzdx, dzdy))
    aspect = np.arctan2(-dzdx, dzdy)
    az, alt = np.deg2rad(azimuth), np.deg2rad(altitude)
    return np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)


def save_outputs(dem, fits, sites, xs, ys, turbines, png="windrunner_candidates.png",
                 csv="windrunner_candidates.csv"):
    import matplotlib.pyplot as plt
    import pandas as pd
    from pyproj import Transformer

    extent = [xs.min(), xs.max(), ys.min(), ys.max()]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(hillshade(dem), cmap="gray", extent=extent, origin="upper")
    ax.imshow(np.ma.masked_where(~fits, fits), cmap="autumn", alpha=0.25, extent=extent, origin="upper")
    if turbines is not None:
        ax.scatter(turbines[0], turbines[1], s=3, c="black", label="turbines")
    for s in sites:
        a_end, b_end, _ = runway_ends(s["x"], s["y"], s["angle_deg"], s.get("strip_length_m", STRIP_LENGTH_M))
        ax.plot([a_end[0], b_end[0]], [a_end[1], b_end[1]], color="cyan", lw=3)
        ax.annotate(f'#{s["rank"]}', (s["x"], s["y"]), xytext=(6, 6), textcoords="offset points",
                    color="blue", fontsize=10, fontweight="bold")
    ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3])
    ax.set_title(f"Top {len(sites)} WindRunner strip sites (cyan, ranked by flatness)   "
                 "Light orange: anywhere a strip fits   Black: turbines", fontsize=9)
    ax.set_xlabel("UTM easting (m)"); ax.set_ylabel("UTM northing (m)")
    fig.tight_layout(); fig.savefig(png, dpi=150)
    print("Saved", png)

    if sites:
        to_ll = Transformer.from_crs(UTM_CRS, "EPSG:4326", always_xy=True)
        df = pd.DataFrame(sites)
        df["lon"], df["lat"] = to_ll.transform(df["x"].values, df["y"].values)
        df.to_csv(csv, index=False)
        print(f"Saved {len(df)} ranked sites to {csv}")
    else:
        print("No sites passed the filters; try a larger area or loosen the settings.")


# ----------------------------------------------------------------------------- reusable pipeline
# The tunable knobs. run() takes a dict with any of these keys; anything missing uses the default.
DEFAULT_SETTINGS = {
    "max_slope_pct": MAX_SLOPE_PCT,
    "min_separation_m": MIN_SEPARATION_M,
    "max_dist_to_turbine_m": MAX_DIST_TO_TURBINE_M,
    "min_turbine_clearance_m": MIN_TURBINE_CLEARANCE_M,
    "top_n": TOP_N,
    "strip_length_m": STRIP_LENGTH_M,
}


def prepare(cache="layers_cache.npz"):
    """
    Download (or reuse) everything the analysis needs. The first run downloads from Planetary
    Computer and saves a local cache; later runs load the cache in a second, which is what makes
    the agent tuner practical. Delete the cache file to force a fresh download.
    """
    import os
    from pyproj import Transformer

    if os.path.exists(cache):
        z = np.load(cache)
        dem, landcover, xs, ys = z["dem"], z["landcover"], z["xs"], z["ys"]
        print("Loaded elevation and land cover from", cache)
    else:
        dem, landcover, xs, ys = load_layers()
        np.savez_compressed(cache, dem=dem, landcover=landcover, xs=xs, ys=ys)
        print("Saved", cache)

    turbines = load_turbines()
    turbines_xyh = None
    if turbines is not None:
        to_utm = Transformer.from_crs("EPSG:4326", UTM_CRS, always_xy=True)
        tx, ty = to_utm.transform(turbines[0], turbines[1])
        turbines_xyh = (np.asarray(tx), np.asarray(ty), turbines[2])
    return {"dem": dem, "landcover": landcover, "xs": xs, "ys": ys,
            "slope": slope_percent(dem), "turbines": turbines_xyh}


def run(prep, settings=None):
    """Run the screen with the given settings. Returns (sites, stats, fits)."""
    s = {**DEFAULT_SETTINGS, **(settings or {})}
    suitable = suitable_mask(prep["slope"], prep["landcover"], max_slope=s["max_slope_pct"])
    fits, best_angle, best_slope = find_strips(suitable, prep["slope"], length_m=s["strip_length_m"])
    sites, skipped = select_sites(fits, best_angle, best_slope, prep["xs"], prep["ys"], prep["dem"],
                                  prep["turbines"], top_n=int(s["top_n"]), min_sep=s["min_separation_m"],
                                  max_dist=s["max_dist_to_turbine_m"], min_clear=s["min_turbine_clearance_m"],
                                  length_m=s["strip_length_m"])
    stats = {
        "settings": s,
        "suitable_area_pct": round(float(suitable.mean() * 100), 2),
        "strip_center_pixels": int(fits.sum()),
        "n_sites": len(sites),
        "skipped_for_blocked_approach": skipped,
    }
    if sites:
        stats["best_mean_slope_pct"] = min(x["mean_slope_pct"] for x in sites)
        stats["worst_mean_slope_pct"] = max(x["mean_slope_pct"] for x in sites)
        stats["worst_end_to_end_grade_pct"] = max(x["end_to_end_grade_pct"] for x in sites)
        d = [x["nearest_turbine_m"] for x in sites if x["nearest_turbine_m"] is not None]
        if d:
            stats["median_nearest_turbine_m"] = float(np.median(d))
    return sites, stats, fits


def main(settings=None, png="windrunner_candidates.png", csv="windrunner_candidates.csv"):
    import json
    prep = prepare()
    sites, stats, fits = run(prep, settings)
    print(json.dumps(stats, indent=2))
    save_outputs(prep["dem"], fits, sites, prep["xs"], prep["ys"], prep["turbines"], png=png, csv=csv)
    # the report script reads this so it knows which settings produced the table
    with open("run_settings.json", "w") as f:
        json.dump(stats, f, indent=2)
    return sites, stats


if __name__ == "__main__":
    main()
