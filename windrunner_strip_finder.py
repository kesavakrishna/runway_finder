"""
WindRunner airstrip finder: a rough first-pass screen for places near a wind farm
where a ~1,830 m (6,000 ft) semi-prepared airstrip could fit.

THE QUESTION IT ANSWERS
  In a ~45 x 52 km area around Limon, Colorado, where could a 1,830 m x 90 m strip sit on flat,
  open ground, 1-10 km from the wind turbines, with no turbine blocking the approach path?
  No AI is involved in this file. It is pure computation, and every other script relies on its numbers.

DATA (all free)
  - Copernicus DEM GLO-30 (Planetary Computer)   -> elevation every 30 m, used to compute slope
  - ESA WorldCover 2021 (Planetary Computer)     -> land cover, rules out water, trees, buildings, wetlands
  - US Wind Turbine Database (USGS), optional    -> turbine locations and heights
    Download the CSV zip from https://energy.usgs.gov/uswtdb/data/ , unzip it, and put the .csv
    next to this script. The script uses any file named like uswtdb*.csv.

WHAT IT DOES, STEP BY STEP (the STEP numbers match the section headers below)
  1. Get the data: download elevation and land cover onto one shared 30 m grid, and load the turbines.
  2. Slope, then a yes/no map: mark each 30 m square that is flat enough (heights smoothed over 90 m)
     AND buildable.
  3. The sliding stamp: slide a runway-shaped stamp over the yes/no map at 12 angles and find every
     spot where the whole runway lands on "yes" squares. Remember the flattest angle at each spot.
  4. Pick distinct sites: take the flattest spot that is 1-10 km from a turbine, check its approach
     (step 5), accept it if clear, then rule out everything within 5 km so the next pick is a different place.
  5. The approach check: is any turbine tall enough to poke through the invisible landing ramp off
     either end of the runway (a simplified FAA Part 77 surface)?
  6. Outputs: save a map (PNG) and a ranked table (CSV).
  7. The reusable split: prepare() does the slow loading once (and caches it on disk); run() does the
     fast analysis and can be called many times with different settings.

LIMITS: this is a screening tool, not engineering. Real siting would also need: finer elevation data,
soil bearing strength, drainage and flood risk, land ownership, roads to the turbine pads,
prevailing winds (runways are aligned into the wind), airspace, the exact Part 77 surfaces, and
aircraft performance at this elevation (thin air in hot weather means a longer takeoff roll).

Install (on your laptop):
  pip install pystac-client planetary-computer odc-stac rioxarray
  pip install numpy scipy matplotlib pyproj requests pandas
Run:
  python windrunner_strip_finder.py
"""

import glob

import numpy as np
from scipy import ndimage

import place
import soil_map
import wind
from scipy.signal import fftconvolve

# ============================================================================= SETTINGS
# Every number the analysis uses lives here, so nothing important is hidden deeper in the code.

# Area of interest: around Limon, Colorado (several wind farms), or the place you ask for (see place.py):
#   python run_all.py --place "Sweetwater, TX"
# place.BBOX is the area's box, and place.UTM_CRS its map projection. UTM coordinates are in meters, so
# distances are simple math (Pythagoras) instead of latitude/longitude trigonometry.
RES_M = 30                      # size of one grid square in meters (matches the 30 m elevation data)

STRIP_LENGTH_M = 1830           # ~6,000 ft, WindRunner's stated runway length
STRIP_WIDTH_M = 90              # runway plus some margin
MAX_SLOPE_PCT = 1.5             # how steep ONE 30 m square may be (1.5% = 0.45 m rise across 30 m).
                                # Large-aircraft runways are usually kept to roughly 1-1.5% grade.
# Two ways to stop small height errors in the 30 m data from rejecting good ground. validate.py
# found that with neither (every square <= 1.5%), the screen rejected 31 of 35 REAL runways on the
# plains; with both, it accepts 22 of them. 3 squares = 90 m, the strip's width; 5% is about 7 of
# the ~150 squares under a 1,830 m strip. Set them to 1 and 0 to get the old strict rule back.
SMOOTH_SQUARES = 3              # average heights over an N x N block before measuring slope (1 = off)
ALLOW_WET_PCT = 5.0             # % of squares under a runway allowed on soil that floods (REQ-012;
                                # 100 = ignore soil).
ALLOW_ROUGH_PCT = 5.0           # % of squares under a runway allowed over the slope limit (REQ-011).
                                # Land cover is never relaxed: no runway may cross water or buildings.
ANGLES_DEG = range(0, 180, 15)  # runway directions to try: 0, 15, 30, ... 165 (12 angles). 180+ would
                                # repeat them: a runway pointing north is the same as one pointing south.

# ESA WorldCover land-cover codes we treat as buildable for a dirt strip:
# 20 shrubland, 30 grassland, 40 cropland, 60 bare / sparse vegetation.
# Excluded: 10 trees, 50 built-up, 70 snow/ice, 80 water, 90 wetland, 95 mangroves, 100 moss/lichen.
SUITABLE_LANDCOVER = [20, 30, 40, 60]

MAX_DIST_TO_TURBINE_M = 10_000  # site should be within 10 km of the wind farm...
MIN_TURBINE_CLEARANCE_M = 1_000 # ...but not right next to a turbine
TOP_N = 15                      # report at most this many sites
MIN_SEPARATION_M = 5_000        # chosen sites must be at least this far apart

# The approach surface: an invisible ramp rising from each runway end. Planes come down along it to
# land, and no turbine may stick up through it (see approach_penetrations() for a diagram).
# Approximate values, roughly like a non-precision instrument runway; check them against
# 14 CFR 77.19 before relying on them.
PRIMARY_EXT_M = 61              # the ramp starts ~200 ft beyond the runway end
APPROACH_LEN_M = 3048           # ...and runs ~10,000 ft (3,048 m) outward
APPROACH_INNER_W_M = 152        # ~500 ft wide where it starts
APPROACH_OUTER_W_M = 1067       # ~3,500 ft wide at the far end (it widens like a wedge)
APPROACH_SLOPE = 34             # 34:1 -> rises 1 m for every 34 m outward (~90 m up at the far end)
DEFAULT_TURBINE_HEIGHT_M = 150  # used when the database has no height for a turbine
TURBINE_MARGIN_DEG = 0.1        # also load turbines ~10 km past the map edge (they can block an approach)

# Search details
MISSING_SLOPE_PCT = 100.0       # squares with no slope data count as 100% steep, so they never look flat
FFT_ROUNDING_SLACK = 0.5        # the FFT gives 60.9999 instead of 61; this slack still counts it as a fit
BLOCKED_RULE_OUT_M = 90         # after a blocked approach, skip this far around it and try the next spot
MAX_TRIES = 20_000              # safety limit so the site-picking loop always ends

SAME_AREA_M = 10 * RES_M        # saved maps whose edges are this close to the area's count as the same area

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
API_TIMEOUT_S = 60              # give up on the online turbine API after this many seconds


# ============================================================================= STEP 1: GET THE DATA
def load_layers(bbox=None, crs=None, res=RES_M):
    """
    Download elevation and land cover for the area, both on ONE shared 30 m grid.

    Returns (dem, landcover, xs, ys):
      dem        2D array of ground heights in meters (DEM = digital elevation model)
      landcover  2D array of land-cover codes (20, 30, 40, ... see SUITABLE_LANDCOVER)
      xs, ys     the map coordinates (UTM meters) of each column and each row

    "Shared grid" is the key idea: afterwards dem[r, c] and landcover[r, c] describe the SAME
    30 m square, so later steps can combine them with simple array math.
    """
    import planetary_computer
    import pystac_client
    from odc.stac import load as stac_load
    bbox, crs = bbox or place.BBOX, crs or place.UTM_CRS

    # STAC is a standard search API for map and satellite data. We ask Microsoft's Planetary
    # Computer catalog which data tiles cover our area. sign_inplace adds short-lived access
    # tokens so the files can actually be downloaded.
    catalog = pystac_client.Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    dem_items = catalog.search(collections=["cop-dem-glo-30"], bbox=bbox).item_collection()
    lc_items = catalog.search(collections=["esa-worldcover"], bbox=bbox, datetime="2021").item_collection()
    print(f"Found {len(dem_items)} DEM tiles and {len(lc_items)} land-cover tiles")

    # Load elevation onto a 30 m grid in UTM. "bilinear" blends neighboring heights smoothly,
    # which suits elevation because heights change gradually.
    dem_ds = stac_load(dem_items, bands=["data"], bbox=bbox, crs=crs, resolution=res,
                       groupby="solar_day", resampling="bilinear")
    # like=dem_ds puts land cover on exactly the same squares as the elevation grid.
    # "nearest" takes the closest value instead of blending, because land-cover codes are categories:
    # blending grass (30) and water (80) into 55 would be meaningless.
    lc_ds = stac_load(lc_items, bands=["map"], like=dem_ds,
                      groupby="solar_day", resampling="nearest")

    # The loaded data has a time dimension (one snapshot here); isel(time=0) takes that snapshot.
    dem = dem_ds["data"].isel(time=0).values.astype("float64")
    landcover = lc_ds["map"].isel(time=0).values
    return dem, landcover, dem_ds["x"].values, dem_ds["y"].values


def load_turbines(bbox=None, margin_deg=TURBINE_MARGIN_DEG):
    """
    Turbine longitude, latitude and total height (m) from the US Wind Turbine Database.
    Uses a local CSV (uswtdb*.csv next to the script) if present, otherwise tries the online API.
    Returns None if neither works, and the analysis continues without turbines.

    We keep turbines slightly OUTSIDE the area too (margin_deg, roughly 10 km),
    because a turbine just past the edge of the map can still sit in a runway's approach path.
    """
    bbox = bbox or place.BBOX
    lo_x, lo_y = bbox[0] - margin_deg, bbox[1] - margin_deg
    hi_x, hi_y = bbox[2] + margin_deg, bbox[3] + margin_deg
    box = (lo_x, lo_y, hi_x, hi_y)
    files = sorted(glob.glob("uswtdb*.csv"))
    try:
        if files:
            lon, lat, h = turbines_from_csv(files[-1], box)
            source = files[-1]
        else:
            lon, lat, h = turbines_from_api(box)
            source = "USGS API"
        # Missing heights are blank (NaN) or negative in the database; replace them with 150 m.
        h = np.where(np.isfinite(h) & (h > 0), h, DEFAULT_TURBINE_HEIGHT_M)
        print(f"Loaded {len(lon)} turbines from {source}")
        return lon, lat, h
    except Exception as e:  # keep going without turbines
        print("Could not load turbines (continuing without them). Download the CSV from "
              "https://energy.usgs.gov/uswtdb/data/ and put it next to this script. Error:", e)
        return None


def turbines_from_csv(path, box):
    """Turbines inside box (lo_x, lo_y, hi_x, hi_y) from the downloaded USGS CSV."""
    import pandas as pd
    lo_x, lo_y, hi_x, hi_y = box
    # The CSV covers every turbine in the US (~28 columns). We only need 3:
    # xlong, ylat = position; t_ttlh = total height to blade tip, in meters.
    df = pd.read_csv(path, usecols=["xlong", "ylat", "t_ttlh"])
    in_box = (df.xlong >= lo_x) & (df.xlong <= hi_x) & (df.ylat >= lo_y) & (df.ylat <= hi_y)
    df = df[in_box]
    return df.xlong.to_numpy(float), df.ylat.to_numpy(float), df.t_ttlh.to_numpy(float)


def turbines_from_api(box):
    """Turbines inside box (lo_x, lo_y, hi_x, hi_y) from the USGS online API."""
    import requests
    lo_x, lo_y, hi_x, hi_y = box
    url = "https://energy.usgs.gov/api/uswtdb/v1/turbines"
    params = [("xlong", f"gte.{lo_x}"), ("xlong", f"lte.{hi_x}"),
              ("ylat", f"gte.{lo_y}"), ("ylat", f"lte.{hi_y}")]
    r = requests.get(url, params=params, timeout=API_TIMEOUT_S)
    r.raise_for_status()
    rows = r.json()
    lon = np.array([t["xlong"] for t in rows], dtype=float)
    lat = np.array([t["ylat"] for t in rows], dtype=float)
    h = np.array([t.get("t_ttlh") or -1 for t in rows], dtype=float)
    return lon, lat, h


# ========================================================================== STEP 2: SLOPE, THEN A YES/NO MAP
def slope_percent(dem, res=RES_M, smooth_squares=1):
    """
    Slope of every square as percent grade (rise / run * 100).

    np.gradient gives how fast the height changes per meter in each direction: dzdy along the rows
    (north-south) and dzdx along the columns (east-west). np.hypot combines the two into the
    steepest direction (Pythagoras), and * 100 turns it into percent.

    smooth_squares > 1 first replaces each height with the average of an N x N block around it.
    A 0.25 m error between two squares 60 m apart already reads as a 0.4% slope, so smoothing
    keeps those errors from looking like real bumps.
    """
    smooth_squares = int(round(smooth_squares))
    if smooth_squares > 1:
        dem = ndimage.uniform_filter(dem, smooth_squares)
    dzdy, dzdx = np.gradient(dem, res)
    return np.hypot(dzdx, dzdy) * 100.0


def suitable_mask(slope_pct, landcover, max_slope=MAX_SLOPE_PCT, ok_classes=SUITABLE_LANDCOVER):
    """
    The yes/no map: True where a square is flat enough AND has buildable land cover.
    "&" means "and", applied to every square at once. isfinite() drops squares with missing data.
    In the default area about 30% of squares pass.
    """
    return (slope_pct <= max_slope) & np.isin(landcover, ok_classes) & np.isfinite(slope_pct)


# ============================================================================= STEP 3: THE SLIDING STAMP
def strip_footprint(length_px, width_px, angle_deg):
    """
    The runway "stamp": a True/False picture of the runway rectangle, rotated to angle_deg.
    At 30 m squares, the 1,830 m x 90 m runway is about 61 x 3 squares.

    How it works: make a square grid of (x, y) offsets around a center point, rotate every offset
    into the runway's own direction ("along" the runway and "across" it), then keep the squares
    whose along/across distances fall inside the rectangle. The grid is made big enough to hold
    the rectangle at any angle.
    """
    half = int(np.ceil(length_px / 2)) + width_px
    yy, xx = np.mgrid[-half:half + 1, -half:half + 1]
    a = np.deg2rad(angle_deg)
    along = xx * np.cos(a) + yy * np.sin(a)        # distance along the runway axis
    across = -xx * np.sin(a) + yy * np.cos(a)      # distance across it
    return (np.abs(along) <= length_px / 2) & (np.abs(across) <= width_px / 2)


def find_strips(mask, slope_pct, length_m=STRIP_LENGTH_M, width_m=STRIP_WIDTH_M, res=RES_M,
                angles=ANGLES_DEG, allow_share=0.0, hard_mask=None, wet=None, allow_wet_share=1.0):
    """
    For every square: could a runway centered here fit entirely on "yes" squares (at any of the
    12 angles)? And what is the average slope under it at the flattest angle that fits?
    With allow_share > 0, up to that share of the squares may be "no", but never a square that is
    False in hard_mask (the land-cover rule). With a `wet` map, at most allow_wet_share may be wet.

    THE IDEA: picture a rubber stamp shaped like the runway. Press it on the yes/no map at one
    position and count the "yes" squares under it. If the count equals the stamp's size, the whole
    runway fits there. Then move one square over and repeat... for ~2.6 million positions x 12 angles.

    Doing that one position at a time would be slow. "Slide the stamp and add up what's under it" is
    exactly what a CONVOLUTION computes, and the FFT method computes it for every position at once.
    Sliding the same stamp over the slope map instead gives the total slope under the runway, and
    dividing by the stamp's size gives the average slope.

    Returns three grids, each the same size as the map:
      fits_any    True where a runway centered on that square fits at some angle
      best_angle  the angle with the lowest average slope there (NaN where nothing fits)
      best_slope  that lowest average slope, in percent (inf where nothing fits)
    """
    length_px = length_m / res
    width_px = max(1, round(width_m / res))
    m = mask.astype("float32")                     # yes/no map as numbers: yes = 1, no = 0
    s = np.where(np.isfinite(slope_pct), slope_pct, MISSING_SLOPE_PCT).astype("float32")
    fits_any = np.zeros(mask.shape, dtype=bool)
    best_angle = np.full(mask.shape, np.nan)
    best_slope = np.full(mask.shape, np.inf)
    for ang in angles:
        fp = strip_footprint(length_px, width_px, ang)
        # Convolution flips the stamp, so pre-flip it to cancel that out.
        k = fp[::-1, ::-1].astype("float32")
        counts = fftconvolve(m, k, mode="same")    # number of "yes" squares under the stamp, everywhere
        fits = counts >= fp.sum() * (1 - allow_share) - FFT_ROUNDING_SLACK   # enough squares were "yes"
        if allow_share > 0 and hard_mask is not None:
            hard_counts = fftconvolve(hard_mask.astype("float32"), k, mode="same")
            fits &= hard_counts >= fp.sum() - FFT_ROUNDING_SLACK           # and none breaks the hard rule
        if wet is not None and allow_wet_share < 1:
            wet_counts = fftconvolve(wet.astype("float32"), k, mode="same")
            most_wet = np.floor(fp.sum() * allow_wet_share)   # whole squares, or the slack lets one extra in
            fits &= wet_counts <= most_wet + FFT_ROUNDING_SLACK
        mean_slope = fftconvolve(s, k, mode="same") / fp.sum()  # average slope under the stamp
        better = fits & (mean_slope < best_slope)             # fits AND flatter than any angle so far
        best_angle[better] = ang
        best_slope[better] = mean_slope[better]
        fits_any |= fits                                      # "|=" means: True if it fit at ANY angle
    # A runway can't hang off the edge of the map, so blank out a border as wide as half a runway.
    edge = int(np.ceil(length_px / 2)) + width_px
    blank_border(fits_any, edge, False)
    blank_border(best_slope, edge, np.inf)
    return fits_any, best_angle, best_slope


def blank_border(grid, edge, value):
    """Overwrite a band `edge` squares wide around all four sides of the grid."""
    grid[:edge, :] = grid[-edge:, :] = value
    grid[:, :edge] = grid[:, -edge:] = value


# ============================================================================= RUNWAY GEOMETRY HELPERS
def sample_grid(grid, xs, ys, x, y):
    """
    Value of a grid (e.g. elevation) at map coordinates x, y, using the nearest square.
    Converts meters to a row/column number: (x - first column's x) / square size.
    clip() keeps points just off the map on the nearest edge square instead of crashing.
    """
    c = int(np.clip(round((x - xs[0]) / (xs[1] - xs[0])), 0, len(xs) - 1))
    r = int(np.clip(round((y - ys[0]) / (ys[1] - ys[0])), 0, len(ys) - 1))
    return float(grid[r, c])


def runway_ends(x, y, angle_deg, length_m=STRIP_LENGTH_M):
    """
    Map coordinates of both runway ends, plus u: an arrow 1 m long pointing along the runway.
    The ends are the center plus or minus half the runway length in the direction of u.

    Why "-sin": the angle is measured on the grid (columns go right, rows go DOWN), but on the
    map north goes UP. So a grid direction (cos a, sin a) is (cos a, -sin a) on the map.
    """
    a = np.deg2rad(angle_deg)
    u = np.array([np.cos(a), -np.sin(a)])
    half = length_m / 2
    return np.array([x, y]) + half * u, np.array([x, y]) - half * u, u


def runway_heading(angle_deg):
    """
    Compass heading of the runway (0-180, true north) and an airport-style name like '10/28'.

    Grid angle 0 points east, which is compass 90 degrees, hence 90 + angle. "% 180" because a
    runway works in both directions (105 degrees one way is 285 the other).
    Runway names are the heading / 10 in each direction: 105 -> "10", and the opposite end "28".
    Real runway numbers use magnetic headings, which differ by a few degrees in Colorado.
    """
    heading = (90 + angle_deg) % 180
    n1 = int(round(heading / 10)) % 36 or 36
    n2 = (n1 + 18 - 1) % 36 + 1                 # the opposite end is 180 degrees (18 runway numbers) away
    a, b = sorted((n1, n2))
    return heading, f"{a:02d}/{b:02d}"


# ============================================================================= STEP 5: THE APPROACH CHECK
# (Step 5 appears before step 4 here because select_sites() in step 4 calls this function.)
def approach_penetrations(x, y, angle_deg, dem, xs, ys, turbines, length_m=STRIP_LENGTH_M):
    """
    Count turbines that block the runway at (x, y). 0 means the approach is clear.
    turbines = (tx, ty, height_m): arrays of turbine positions (UTM meters) and blade-tip heights.

    When a plane lands it comes down along a gentle invisible ramp toward the runway end, and the
    FAA rule (Part 77, simplified here) says nothing may stick up through it:

      SIDE VIEW: the ramp rises 1 m for every 34 m outward
                                                   __--  ~90 m up at the far end (3,048 m out)
                                   ^         __--
                                   #   __--
                                   #--         <- only 50 m up at 1,700 m out...
                             __--  #
       ==================__--      #           ...so a 150 m turbine here pokes through: BLOCKED
          runway    ramp starts
                    61 m past the end

      TOP VIEW: the ramp also gets wider as it goes out (152 m -> 1,067 m)
                                        ________________
                        _______-------''                |
       ================|  152 m wide                    |  1,067 m wide
                        '''''''-------________________  |
                       |<----------- 3,048 m --------->|

    For each turbine we need two numbers measured from the RUNWAY's point of view:
      s = how far OUT along the centerline     d = how far to the SIDE of the centerline
    Map coordinates are east/north, but the runway can point any direction, so we convert.
    u is an arrow 1 m long pointing along the runway, perp is one pointing sideways, and the "@"
    operator (a dot product) answers "how much of this offset goes in the arrow's direction?".
    It turns "500 m east, 300 m north" into "540 m out from the runway, 220 m to the left".

    A turbine blocks the approach when all three are true:
      1. 0 <= s <= 3,048 m                       (it's not behind the ramp or past its far end)
      2. d <= half the ramp's width at s         (it's under the ramp, not off to the side)
      3. turbine top > ramp height at s          (ground + blade-tip height > runway-end height + s / 34)
    Worked example: 1,700 m out and 100 m to the side. The ramp is 662 m wide there (half: 331 m),
    so 100 m is under it. The ramp is 1,700 / 34 = 50 m up, and a 150 m turbine is taller: BLOCKED.
    The same turbine 500 m to the side would be outside the ramp and ignored, however tall.

    Both ends are checked (planes can land from either direction), plus turbines right beside the runway.
    """
    end_a, end_b, u = runway_ends(x, y, angle_deg, length_m)
    perp = np.array([-u[1], u[0]])                 # u turned 90 degrees: the "sideways" arrow
    # Offsets of every turbine from the runway CENTER, then split into along / sideways distances.
    rel_c = np.stack([turbines[0] - x, turbines[1] - y], axis=1)
    along_c, side_c = rel_c @ u, rel_c @ perp
    # Only those within reach of a ramp can block it. Skipping the rest early matters with power lines,
    # which are tens of thousands of points: looking up the ground under each one is the slow part.
    reach = (np.abs(along_c) <= length_m / 2 + PRIMARY_EXT_M + APPROACH_LEN_M) & (np.abs(side_c) <= APPROACH_OUTER_W_M / 2)
    tx, ty, th = (np.asarray(a)[reach] for a in turbines)
    along_c, side_c = along_c[reach], side_c[reach]
    # Check 0: turbines right beside the runway itself (within 76 m of the centerline, along its length).
    along_runway = np.abs(along_c) <= length_m / 2 + PRIMARY_EXT_M
    beside_runway = np.abs(side_c) <= APPROACH_INNER_W_M / 2
    hits = along_runway & beside_runway
    # Each turbine's top = ground height where it stands + its blade-tip height.
    # (sample_grid() for every turbine at once: the nearest square's height)
    cols = np.clip(np.round((tx - xs[0]) / (xs[1] - xs[0])).astype(int), 0, len(xs) - 1)
    rows = np.clip(np.round((ty - ys[0]) / (ys[1] - ys[0])).astype(int), 0, len(ys) - 1)
    t_top = dem[rows, cols] + th
    # Now the ramp off each end. "outward" points away from the runway: +u at one end, -u at the other.
    end_ground_a = sample_grid(dem, xs, ys, end_a[0], end_a[1])
    end_ground_b = sample_grid(dem, xs, ys, end_b[0], end_b[1])
    hits |= pokes_through_ramp(tx, ty, t_top, end_a, end_ground_a, u, perp)
    hits |= pokes_through_ramp(tx, ty, t_top, end_b, end_ground_b, -u, perp)
    return int(hits.sum())                         # True counts as 1, so this counts the blocking turbines


def pokes_through_ramp(tx, ty, t_top, end, end_ground, outward, perp):
    """True for each turbine that sticks up through the approach ramp off one runway end."""
    rel = np.stack([tx - end[0], ty - end[1]], axis=1)      # offsets from this runway END
    s = rel @ outward - PRIMARY_EXT_M                       # how far out, measured from where the ramp starts
    d = np.abs(rel @ perp)                                  # how far to the side (left or right)
    # The ramp's half-width grows in a straight line from 76 m (152 / 2) to 533 m (1,067 / 2).
    widening = (APPROACH_OUTER_W_M - APPROACH_INNER_W_M) * s / APPROACH_LEN_M
    half_w = (APPROACH_INNER_W_M + widening) / 2
    inside = (s >= 0) & (s <= APPROACH_LEN_M) & (d <= half_w)   # checks 1 and 2
    # Ramp height at distance s: ground height at the runway end + s / 34.
    # clip() keeps s from going negative (those turbines are already excluded by "inside").
    surface_top = end_ground + np.clip(s, 0, None) / APPROACH_SLOPE
    return inside & (t_top > surface_top)                   # check 3


# ============================================================================= STEP 4: PICK DISTINCT SITES
def turbine_distance_grid(turbines, xs, ys, shape, res=RES_M):
    """
    Distance in meters from EVERY square to its nearest turbine, computed in one pass.

    Mark the squares that contain a turbine. distance_transform_edt measures, for every square,
    the distance to the nearest False square, so we flip the map (~marks) to make the turbine
    squares the False ones. That gives a distance in squares; * res turns it into meters.
    Turbines outside the map are left out here (they still count in the approach check).
    """
    tx, ty, _ = turbines
    c = np.round((tx - xs[0]) / (xs[1] - xs[0])).astype(int)   # turbine positions -> column numbers
    r = np.round((ty - ys[0]) / (ys[1] - ys[0])).astype(int)   # ...and row numbers
    ok = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1])  # keep only turbines on the map
    if not ok.any():
        return None
    marks = np.zeros(shape, dtype=bool)
    marks[r[ok], c[ok]] = True
    return ndimage.distance_transform_edt(~marks) * res


def select_sites(fits, best_angle, best_slope, xs, ys, dem, turbines=None, top_n=TOP_N,
                 min_sep=MIN_SEPARATION_M, max_dist=MAX_DIST_TO_TURBINE_M,
                 min_clear=MIN_TURBINE_CLEARANCE_M, res=RES_M, max_tries=MAX_TRIES, length_m=STRIP_LENGTH_M,
                 obstacles=None):
    """
    Choose up to top_n distinct runway sites, best (flattest) first. A "greedy" loop:

      1. Give every square a score = its average slope. Squares where no runway fits, or that are
         not 1-10 km from a turbine, get "infinity", meaning "not allowed".
      2. Take the square with the lowest score (the flattest allowed spot).
      3. Run the approach check (step 5), against turbines and any other obstacles (power lines, towers).
         - Blocked: rule out a small 90 m circle around it, so the next try is a nearby spot.
         - Clear:   accept it, then rule out a big 5 km circle around it.
      4. Repeat until we have top_n sites or nothing allowed is left.

    The 5 km rule-out is what makes the sites DISTINCT. Without it, the "top 15" would all be the
    same field shifted 30 m at a time. "Greedy" means best-first, not the best possible combination
    of sites, which is fine for a first-pass screen.
    Returns (list of site dicts, number of spots skipped for blocked approaches).
    """
    has_turbines = turbines is not None and len(turbines[0])
    dist = turbine_distance_grid(turbines, xs, ys, fits.shape, res) if has_turbines else None
    score = allowed_scores(fits, best_slope, dist, min_clear, max_dist)

    sites, tries, skipped = [], 0, 0
    while len(sites) < top_n and tries < max_tries:
        i = int(np.argmin(score))                 # position of the lowest score (flattest allowed spot)
        if not np.isfinite(score.flat[i]):        # the best left is "infinity": nothing allowed remains
            break
        tries += 1
        r, c = np.unravel_index(i, score.shape)   # argmin gives one number; turn it into (row, column)
        x, y, ang = float(xs[c]), float(ys[r]), float(best_angle[r, c])
        pen = obstacle_pen = None
        if turbines is not None:
            pen = approach_penetrations(x, y, ang, dem, xs, ys, turbines, length_m)
        if obstacles is not None and not pen:
            obstacle_pen = approach_penetrations(x, y, ang, dem, xs, ys, obstacles, length_m)
        if pen or obstacle_pen:                           # blocked approach: try nearby spots instead
            skipped += 1
            rule_out(score, r, c, BLOCKED_RULE_OUT_M, res)
            continue
        nearest = None if dist is None else round(float(dist[r, c]))
        sites.append(site_record(len(sites) + 1, x, y, ang, float(best_slope[r, c]),
                                 dem, xs, ys, length_m, nearest, pen, obstacle_pen))
        rule_out(score, r, c, min_sep, res)
    print(f"Chose {len(sites)} sites ({skipped} spots skipped for blocked approaches)")
    return sites, skipped


def allowed_scores(fits, best_slope, dist, min_clear, max_dist):
    """
    Every square's score is its average slope (lower is better). "Infinity" means not allowed:
    no runway fits there, or it is too close to, or too far from, a turbine.
    """
    score = np.where(fits, best_slope, np.inf).astype("float64")
    if dist is not None:
        wrong_distance = (dist < min_clear) | (dist > max_dist)
        score[wrong_distance] = np.inf
    return score


def rule_out(score, r, c, radius_m, res=RES_M):
    """Set the score to infinity ("not allowed") in a circle of radius_m around square (r, c)."""
    rad = int(np.ceil(radius_m / res))
    r0, r1 = max(0, r - rad), min(score.shape[0], r + rad + 1)   # a box around the circle,
    c0, c1 = max(0, c - rad), min(score.shape[1], c + rad + 1)   # trimmed at the map edges
    yy, xx = np.ogrid[r0 - r:r1 - r, c0 - c:c1 - c]
    in_circle = yy ** 2 + xx ** 2 <= rad ** 2                     # x^2 + y^2 <= radius^2
    score[r0:r1, c0:c1][in_circle] = np.inf


def site_record(rank, x, y, ang, mean_slope, dem, xs, ys, length_m, nearest, pen, obstacle_pen=None):
    """
    One row of the results table, for a site whose approach is clear. Without the obstacle data,
    obstacle_penetrations is left out, so REQ-013 shows NO DATA instead of a pass nobody checked.
    """
    end_a, end_b, _ = runway_ends(x, y, ang, length_m)
    height_a = sample_grid(dem, xs, ys, *end_a)                   # ground height at each end
    height_b = sample_grid(dem, xs, ys, *end_b)
    heading, name = runway_heading(ang)
    return {
        "rank": rank, "x": x, "y": y, "angle_deg": ang,
        "true_heading_deg": heading, "approx_runway": name,
        "mean_slope_pct": round(max(0.0, mean_slope), 3),        # max() hides tiny FFT rounding noise
        # height difference between the two ends / runway length (a different measure from mean slope)
        "end_to_end_grade_pct": round(abs(height_a - height_b) / length_m * 100, 3),
        "strip_length_m": length_m,
        "elevation_m": round((height_a + height_b) / 2, 1),
        "nearest_turbine_m": nearest,
        "part77_penetrations": pen,
    } | ({} if obstacle_pen is None else {"obstacle_penetrations": obstacle_pen})


# ============================================================================= STEP 6: OUTPUTS
def hillshade(dem, res=RES_M, azimuth=315, altitude=45):
    """
    Shaded-relief picture of the terrain, only used as the map's gray background.
    It imagines a light shining from the northwest (azimuth 315 degrees), 45 degrees above the
    horizon: slopes facing the light come out bright, slopes facing away come out dark.
    """
    dzdy, dzdx = np.gradient(dem, res)
    slope = np.arctan(np.hypot(dzdx, dzdy))
    aspect = np.arctan2(-dzdx, dzdy)
    az, alt = np.deg2rad(azimuth), np.deg2rad(altitude)
    return np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)


def save_outputs(dem, fits, sites, xs, ys, turbines, png="windrunner_candidates.png",
                 csv="windrunner_candidates.csv"):
    """
    Save the map (PNG) and the ranked table (CSV).
    The map is drawn in layers: gray shaded terrain, light orange wherever a runway fits,
    black turbine dots, cyan runway lines, and blue rank labels.
    The CSV gets longitude/latitude columns too, so sites can be pasted into Google Maps.
    """
    save_map(dem, fits, sites, xs, ys, turbines, png)
    save_table(sites, csv)


def save_map(dem, fits, sites, xs, ys, turbines, png):
    """Draw the map layers described in save_outputs() and save it as a PNG."""
    fig = map_figure(dem, fits, sites, xs, ys, turbines)
    fig.savefig(png, dpi=150)
    print("Saved", png)


def map_figure(dem, fits, sites, xs, ys, turbines):
    """The map as a matplotlib figure (app.py shows it on screen instead of saving it)."""
    import matplotlib.pyplot as plt

    extent = [xs.min(), xs.max(), ys.min(), ys.max()]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(hillshade(dem), cmap="gray", extent=extent, origin="upper")
    ax.imshow(np.ma.masked_where(~fits, fits), cmap="autumn", alpha=0.25, extent=extent, origin="upper")
    if turbines is not None:
        ax.scatter(turbines[0], turbines[1], s=3, c="black", label="turbines")
    for s in sites:
        length_m = s.get("strip_length_m", STRIP_LENGTH_M)
        a_end, b_end, _ = runway_ends(s["x"], s["y"], s["angle_deg"], length_m)
        ax.plot([a_end[0], b_end[0]], [a_end[1], b_end[1]], color="cyan", lw=3)
        ax.annotate(f'#{s["rank"]}', (s["x"], s["y"]), xytext=(6, 6), textcoords="offset points",
                    color="blue", fontsize=10, fontweight="bold")
    ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3])
    ax.set_title(f"Top {len(sites)} WindRunner strip sites (cyan, ranked by flatness)   "
                 "Light orange: anywhere a strip fits   Black: turbines", fontsize=9)
    ax.set_xlabel("UTM easting (m)"); ax.set_ylabel("UTM northing (m)")
    fig.tight_layout()
    return fig


def save_table(sites, csv):
    """Save the ranked sites as a CSV, adding longitude/latitude columns."""
    import pandas as pd
    from pyproj import Transformer

    if sites:
        # Convert UTM meters back to longitude/latitude (EPSG:4326 is the standard GPS system).
        to_ll = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
        df = pd.DataFrame(sites)
        df["lon"], df["lat"] = to_ll.transform(df["x"].values, df["y"].values)
        df.to_csv(csv, index=False)
        print(f"Saved {len(df)} ranked sites to {csv}")
    else:
        print("No sites passed the filters; try a larger area or loosen the settings.")


# ============================================================================= STEP 7: THE REUSABLE SPLIT
# The knobs that run() accepts. Pass a dict with any of these keys; anything missing uses the default.
# agent_tuner.py changes these to search for better settings, and digital_thread.py fills them in
# from the system model (windrunner_ground_ops.sysml).
DEFAULT_SETTINGS = {
    "max_slope_pct": MAX_SLOPE_PCT,
    "min_separation_m": MIN_SEPARATION_M,
    "max_dist_to_turbine_m": MAX_DIST_TO_TURBINE_M,
    "min_turbine_clearance_m": MIN_TURBINE_CLEARANCE_M,
    "top_n": TOP_N,
    "strip_length_m": STRIP_LENGTH_M,
    "smooth_squares": SMOOTH_SQUARES,
    "allow_rough_pct": ALLOW_ROUGH_PCT,
    "allow_wet_pct": ALLOW_WET_PCT,
}


def covers_area(xs, ys):
    """True if a saved grid (its column and row coordinates) covers the current place, not another one."""
    from pyproj import Transformer

    to_utm = Transformer.from_crs("EPSG:4326", place.UTM_CRS, always_xy=True)
    wanted = np.array(to_utm.transform_bounds(*place.BBOX))             # left, bottom, right, top in meters
    saved = np.array([xs.min(), ys.min(), xs.max(), ys.max()])
    return bool(np.all(np.abs(saved - wanted) <= SAME_AREA_M))


def prepare(cache=None):
    """
    The SLOW part, done once per script run: load everything the analysis needs.

    There are two separate time-savers here (neither has anything to do with the AI, which never
    sees this data):
      1. The cache FILE saves time BETWEEN runs. Downloading the maps is the slowest part of a run
         and needs the internet, but the land doesn't change. So the first run saves the maps to
         layers_cache.npz, and every later run of any script loads that file in about a second.
         Delete the file to force a fresh download.
         If the saved maps cover a different area (place.BBOX), they are downloaded again.
      2. Returning everything in one dict saves time WITHIN a run. A script calls prepare() once,
         then run() as many times as it likes with the data already in memory. agent_tuner.py does
         this for its 7 trials.

    Returns a dict: dem, landcover, xs, ys (the grid), slope (computed once here), turbines as
    (x, y, height) in UTM meters or None, winds as (direction, speed) arrays or None, and wet, the
    soil map, or None.
    """
    import os
    from pyproj import Transformer

    cache = cache or place.path("layers_cache.npz")
    layers = None
    if os.path.exists(cache):
        with np.load(cache) as z:
            layers = z["dem"], z["landcover"], z["xs"], z["ys"]
        if not covers_area(layers[2], layers[3]):
            print(cache, "covers a different area; downloading the maps again")
            layers = None
    if layers:
        dem, landcover, xs, ys = layers
        print("Loaded elevation and land cover from", cache)
    else:
        dem, landcover, xs, ys = load_layers()
        np.savez_compressed(cache, dem=dem, landcover=landcover, xs=xs, ys=ys)
        print("Saved", cache)

    turbines = load_turbines()
    turbines_xyh = None
    if turbines is not None:
        # The database gives longitude/latitude; convert to UTM meters to match the grid.
        to_utm = Transformer.from_crs("EPSG:4326", place.UTM_CRS, always_xy=True)
        tx, ty = to_utm.transform(turbines[0], turbines[1])
        turbines_xyh = (np.asarray(tx), np.asarray(ty), turbines[2])
    return {"dem": dem, "landcover": landcover, "xs": xs, "ys": ys,
            "slope": slope_percent(dem), "turbines": turbines_xyh, "winds": load_winds(),
            "wet": load_soil_map(xs, ys), "obstacles": load_obstacles()}


def load_obstacles():
    """Power lines and FAA obstacles as (x, y, height) (see obstacles.py), or None if they can't be downloaded."""
    from pyproj import Transformer
    import obstacles                # here, not at the top: obstacles -> roads -> this file would go in a circle
    try:
        return obstacles.load(Transformer.from_crs("EPSG:4326", place.UTM_CRS, always_xy=True))
    except Exception as e:  # keep going without them: REQ-013 then shows NO DATA instead of a result
        print("Could not load power lines and FAA obstacles (continuing without them). Error:", e)
        return None


def load_soil_map(xs, ys):
    """Which squares have soil that floods (see soil_map.py), or None if that can't be downloaded."""
    try:
        return soil_map.load(xs, ys)
    except Exception as e:  # keep going without soil: soil.py still flags the wet sites afterwards
        print("Could not load the soil map (searching without it). Error:", e)
        return None


def load_winds():
    """Five years of hourly winds at the area's airport (see wind.py), or None if they can't be downloaded."""
    try:
        return wind.load_winds()
    except Exception as e:  # keep going without winds: REQ-010 then shows NO DATA instead of a result
        print("Could not load wind observations (continuing without them). Error:", e)
        return None


def add_wind_coverage(sites, winds):
    """Each site's share of hours with an acceptable crosswind for its heading (REQ-010), if winds loaded."""
    if winds is None:
        return
    for site in sites:
        site["wind_coverage_pct"] = round(wind.coverage_pct(site["true_heading_deg"], *winds), 1)


def add_flood_soil(sites, wet, xs, ys):
    """
    How much of each strip is on soil that floods (REQ-012). Without a soil map the column is left out, so
    the requirement shows NO DATA instead of a pass nobody checked.
    """
    if wet is None:
        return
    for site in sites:
        stamp = strip_footprint(site["strip_length_m"] / RES_M, round(STRIP_WIDTH_M / RES_M), site["angle_deg"])
        half = stamp.shape[0] // 2
        row, col = np.argmin(np.abs(ys - site["y"])), np.argmin(np.abs(xs - site["x"]))
        under = wet[row - half:row + half + 1, col - half:col + half + 1][stamp]
        site["flood_soil_pct"] = round(float(under.mean()) * 100, 1)


def strip_grids(dem, landcover, s, angles=ANGLES_DEG, slope=None, wet=None):
    """
    Steps 2 and 3 with settings s: the yes/no map, then where a runway fits.
    `slope` is the unsmoothed slope if it was already computed (prepare() does that once).
    `wet` is the soil map; without it, soil is ignored.
    Returns (suitable, fits, best_angle, best_slope). validate.py calls this too, so it tests
    exactly the rules the screen uses.
    """
    if slope is None or s["smooth_squares"] > 1:
        slope = slope_percent(dem, smooth_squares=s["smooth_squares"])
    suitable = suitable_mask(slope, landcover, max_slope=s["max_slope_pct"])
    buildable = np.isin(landcover, SUITABLE_LANDCOVER)
    fits, best_angle, best_slope = find_strips(suitable, slope, length_m=s["strip_length_m"], angles=angles,
                                               allow_share=s["allow_rough_pct"] / 100, hard_mask=buildable,
                                               wet=wet, allow_wet_share=s["allow_wet_pct"] / 100)
    return suitable, fits, best_angle, best_slope


def run(prep, settings=None):
    """
    The FAST part (about a second): run steps 2-5 with the given settings on prepared data.
    Returns (sites, stats, fits):
      sites  list of site dicts (one per runway, best first)
      stats  the settings used plus summary numbers (site count, best/worst slope, ...)
      fits   the "anywhere a runway fits" grid, used to draw the light orange on the map
    """
    # {**defaults, **settings} merges two dicts; keys in `settings` win over the defaults.
    s = {**DEFAULT_SETTINGS, **(settings or {})}
    suitable, fits, best_angle, best_slope = strip_grids(prep["dem"], prep["landcover"], s,
                                                         slope=prep["slope"], wet=prep.get("wet"))
    sites, skipped = select_sites(fits, best_angle, best_slope, prep["xs"], prep["ys"], prep["dem"],
                                  prep["turbines"], top_n=int(s["top_n"]), min_sep=s["min_separation_m"],
                                  max_dist=s["max_dist_to_turbine_m"], min_clear=s["min_turbine_clearance_m"],
                                  length_m=s["strip_length_m"], obstacles=prep.get("obstacles"))
    add_wind_coverage(sites, prep.get("winds"))
    add_flood_soil(sites, prep.get("wet"), prep["xs"], prep["ys"])
    stats = {
        "settings": s,
        "suitable_area_pct": round(float(suitable.mean() * 100), 2),   # share of squares that passed step 2
        "strip_center_pixels": int(fits.sum()),                         # squares a runway could center on
        "n_sites": len(sites),
        "skipped_for_blocked_approach": skipped,
        "soil_map_used": prep.get("wet") is not None and s["allow_wet_pct"] < 100,
    }
    if sites:
        stats["best_mean_slope_pct"] = min(x["mean_slope_pct"] for x in sites)
        stats["worst_mean_slope_pct"] = max(x["mean_slope_pct"] for x in sites)
        stats["worst_end_to_end_grade_pct"] = max(x["end_to_end_grade_pct"] for x in sites)
        d = [x["nearest_turbine_m"] for x in sites if x["nearest_turbine_m"] is not None]
        if d:
            stats["median_nearest_turbine_m"] = float(np.median(d))
    return sites, stats, fits


def has_turbines_on_map(prep):
    """False if the area has no turbine: there's no wind farm to serve, so the distance rule means nothing."""
    turbines = prep["turbines"]
    return turbines is not None and turbine_distance_grid(turbines, prep["xs"], prep["ys"],
                                                          prep["dem"].shape) is not None


def clear_old_sites():
    """Remove the last run's sites when this run found none, so no later step mistakes them for today's."""
    import os
    for name in ("windrunner_candidates.csv", "windrunner_candidates.png", "run_settings.json"):
        if os.path.exists(place.path(name)):
            os.remove(place.path(name))


def main(settings=None):
    """Run the whole screen once with default settings and save the map, table and run_settings.json."""
    import json
    prep = prepare()
    if place.CENTER and not has_turbines_on_map(prep):
        raise SystemExit("There are no wind turbines in this area, so there is no wind farm to serve.")
    sites, stats, fits = run(prep, settings)
    if place.CENTER:
        stats["wind_station"] = wind.station()
    print(json.dumps(stats, indent=2))
    place.remember()
    if not sites:
        clear_old_sites()
        raise SystemExit("No site in this area passes every rule. In hilly country the only flat ground is often "
                         "river bottom that floods: the app's flood-prone soil slider shows what that rule removes.")
    save_outputs(prep["dem"], fits, sites, prep["xs"], prep["ys"], prep["turbines"],
                 png=place.path("windrunner_candidates.png"), csv=place.path("windrunner_candidates.csv"))
    # site_report.py reads this file so its report knows which settings produced the table
    with open(place.path("run_settings.json"), "w") as f:
        json.dump(stats, f, indent=2)
    return sites, stats


# Only runs when you start this file directly, not when another script imports it.
if __name__ == "__main__":
    main()
