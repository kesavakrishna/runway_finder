"""
Ground check: a second opinion on every site the screen picks, from different elevation data.
(Run order: right after windrunner_strip_finder.py. Needs the internet the first time.)

WHY
  The screen judges flatness from 30 m Copernicus heights, smoothed over 90 m. validate.py showed
  that this misses some roughness: of the 15 sites it picked near Limon, 4 sat on ground rougher than
  a typical real runway when measured with USGS 3DEP bare-earth heights (10 m). The screen's own data
  can't tell those 4 apart from the good ones, so a check with better data is the way to catch them.
  It's a harness step: the code checks the screen's result instead of trusting it. It flags sites,
  it never deletes them; a person decides what to do with a rough one.

WHAT IT DOES
  For each site in windrunner_candidates.csv: download 3DEP around it (cached), measure the typical
  and the roughest squares under the runway, and compare them with the typical real runway
  (RUNWAY_YARDSTICK, measured by validate.py). It adds three columns to the CSV:
  ground_median_slope_pct, ground_p95_slope_pct and ground_check ("flat", "rough" or "no data").

Run:
  python ground_check.py
"""

import os

import numpy as np

import place
import windrunner_strip_finder as w

CACHE_DIR = "validation_cache"   # in the place's folder; shared with validate.py, which reuses the sites
CANDIDATES = "windrunner_candidates.csv"
THREEDEP = "3dep-seamless"       # USGS bare-earth elevation on the Planetary Computer
THREEDEP_GSD = 10                # use its 10 m version (it also has a 30 m one)
NO_DATA_BELOW_M = -1000          # 3DEP marks missing heights with a huge negative number
SITE_MARGIN_M = 300              # ground loaded around each site beyond its ends

# The typical real runway on the eastern Colorado plains, measured with 3DEP by validate.py
# (the median over 35 runways). validate.py re-measures it on every run and warns if these drift.
RUNWAY_YARDSTICK = {"median_slope_pct": 1.02, "p95_slope_pct": 2.01}
GROUND_COLUMNS = ["ground_median_slope_pct", "ground_p95_slope_pct", "ground_earthwork_m3", "ground_check"]


# ============================================================================= RUNWAY GEOMETRY ON A GRID
def grid_angle(u):
    """
    The screen's angle for map direction u. The screen measures angles on the grid, where rows go
    DOWN, so a grid angle a points along (cos a, -sin a) on the map (see w.runway_ends()).
    """
    return float(np.degrees(np.arctan2(-u[1], u[0])) % 180)


def footprint_mask(xs, ys, cx, cy, u, length_m, width_m=w.STRIP_WIDTH_M):
    """True for every 30 m square whose center lies inside the runway rectangle."""
    gx, gy = np.meshgrid(xs - cx, ys - cy)
    along = gx * u[0] + gy * u[1]
    across = -gx * u[1] + gy * u[0]
    return (np.abs(along) <= length_m / 2) & (np.abs(across) <= width_m / 2)


def chip_bbox(cx, cy, half_m, to_lonlat):
    """[min_lon, min_lat, max_lon, max_lat] of a square of half-size half_m around (cx, cy)."""
    lons, lats = to_lonlat.transform([cx - half_m, cx + half_m], [cy - half_m, cy + half_m])
    return [min(lons), min(lats), max(lons), max(lats)]


# ============================================================================= BARE-EARTH HEIGHTS
def load_3dep_chip(name, cx, cy, half_m, to_lonlat):
    """USGS 3DEP bare-earth elevation around (cx, cy), averaged to 30 m squares, cached."""
    path = os.path.join(place.path(CACHE_DIR), f"3dep_{name}.npz")
    if not os.path.exists(path):
        dem, xs, ys = download_3dep(chip_bbox(cx, cy, half_m, to_lonlat))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        np.savez_compressed(path, dem=dem, xs=xs, ys=ys)
    z = np.load(path)
    dem = np.where(z["dem"] > NO_DATA_BELOW_M, z["dem"], np.nan)
    return dem, z["xs"], z["ys"]


def download_3dep(bbox):
    """
    3DEP 10 m heights inside bbox, on a 30 m UTM grid. Read with rioxarray rather than odc-stac,
    because odc-stac silently returned blank heights for some 3DEP tiles (the one around Limon among
    them). Returns a 1 x 1 blank grid if no 10 m tile covers the box.
    """
    import planetary_computer
    import pystac_client
    import rioxarray
    from rasterio.enums import Resampling
    from rioxarray.merge import merge_arrays
    catalog = pystac_client.Client.open(w.STAC_URL, modifier=planetary_computer.sign_inplace)
    found = catalog.search(collections=[THREEDEP], bbox=bbox).item_collection()
    items = [i for i in found if i.properties.get("gsd") == THREEDEP_GSD]
    if not items:
        return np.full((1, 1), np.nan), np.zeros(1), np.zeros(1)
    # The tiles are in longitude/latitude, so the box can cut them directly; masked=True turns
    # their "no data" value into NaN.
    files = [rioxarray.open_rasterio(i.assets["data"].href, masked=True) for i in items]
    try:
        parts = [f.squeeze().rio.clip_box(*bbox) for f in files]
        tile = parts[0] if len(parts) == 1 else merge_arrays(parts)
        # "average" makes each 30 m square the mean of the 10 m squares inside it.
        grid = tile.rio.reproject(place.UTM_CRS, resolution=w.RES_M, resampling=Resampling.average)
        return grid.values.astype("float64"), grid.x.values, grid.y.values
    finally:
        for f in files:     # close the remote files, or GDAL complains when Python exits
            f.close()


# ============================================================================= MEASURING AND JUDGING
def flatness(dem, xs, ys, cx, cy, u, length_m):
    """
    How flat the ground under a runway is. None if there's no data.
      median_slope_pct  the typical 30 m square
      p95_slope_pct     the roughest 5% of squares (ditches, banks, field edges)
      end_to_end_pct    the height difference between the two ends / the length
      earthwork_m3      rough volume of earth to move to grade it (see earthwork_m3())
    """
    under = footprint_mask(xs, ys, cx, cy, u, length_m)
    slope = w.slope_percent(dem)[under]
    if not np.isfinite(slope).any():
        return None
    end_a, end_b, _ = w.runway_ends(cx, cy, grid_angle(u), length_m)
    drop = abs(w.sample_grid(dem, xs, ys, *end_a) - w.sample_grid(dem, xs, ys, *end_b))
    return {"median_slope_pct": round(float(np.nanmedian(slope)), 2),
            "p95_slope_pct": round(float(np.nanpercentile(slope, 95)), 2),
            "end_to_end_pct": round(drop / length_m * 100, 2),
            "earthwork_m3": earthwork_m3(dem, xs, ys, cx, cy, u, under)}


def earthwork_m3(dem, xs, ys, cx, cy, u, under, res=w.RES_M):
    """
    Earth to cut and fill (m3) to grade the strip to the flat, tilted plane that fits it best: the
    height gap between ground and plane, added up over every 30 m square. A cost figure for comparing
    sites, not a design: a real runway also has a crown and a designed profile along its length.
    """
    gx, gy = np.meshgrid(xs - cx, ys - cy)
    along, across, z = (gx * u[0] + gy * u[1])[under], (-gx * u[1] + gy * u[0])[under], dem[under]
    known = np.isfinite(z)
    # The plane: z = a + b * along + c * across, fitted by least squares.
    design = np.column_stack([np.ones(known.sum()), along[known], across[known]])
    plane, *_ = np.linalg.lstsq(design, z[known], rcond=None)
    gap_m = np.abs(z[known] - design @ plane)
    return int(round(gap_m.sum() * res * res, -2))      # to the nearest 100 m3: it's an estimate


def as_flat_as_runways(m, ruler=RUNWAY_YARDSTICK):
    """A site passes if its typical square and its roughest squares are no worse than a real runway's."""
    typical_ok = m["median_slope_pct"] <= ruler["median_slope_pct"]
    rough_ok = m["p95_slope_pct"] <= ruler["p95_slope_pct"]
    return typical_ok and rough_ok


def site_flatness(x, y, angle_deg, length_m, to_lonlat):
    """flatness() of one screen site, from bare-earth heights downloaded around it."""
    _, _, u = w.runway_ends(x, y, angle_deg, length_m)
    name = f"site_{round(x)}_{round(y)}_{round(length_m)}"
    dem, xs, ys = load_3dep_chip(name, x, y, length_m / 2 + SITE_MARGIN_M, to_lonlat)
    return flatness(dem, xs, ys, x, y, u, length_m)


def verdict(m):
    if m is None:
        return "no data"
    return "flat" if as_flat_as_runways(m) else "rough"


def main():
    """Add the ground check columns to the screen's table (replacing them if they're already there)."""
    import pandas as pd
    from pyproj import Transformer
    path = place.path(CANDIDATES)
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    df = pd.read_csv(path).drop(columns=GROUND_COLUMNS, errors="ignore")
    measured = [site_flatness(r.x, r.y, r.angle_deg, r.strip_length_m, to_lonlat) for r in df.itertuples()]
    df["ground_median_slope_pct"] = [m["median_slope_pct"] if m else None for m in measured]
    df["ground_p95_slope_pct"] = [m["p95_slope_pct"] if m else None for m in measured]
    df["ground_earthwork_m3"] = [m["earthwork_m3"] if m else None for m in measured]
    df["ground_check"] = [verdict(m) for m in measured]
    df.to_csv(path, index=False)
    counts = df["ground_check"].value_counts().to_dict()
    print(f"Ground check of {len(df)} sites: {counts}. Saved {path}")


if __name__ == "__main__":
    main()
