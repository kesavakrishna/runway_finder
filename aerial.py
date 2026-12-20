"""
Aerial photo of a site with the runway drawn on: the check a person does by eye.
(USDA NAIP color photos of the US, 0.3-0.6 m, from the Planetary Computer. Used by app.py.)

WHY
  The screen and the ground check read elevation and land-cover maps. Neither sees a farmhouse, a
  fence line, a power line or a center-pivot irrigation circle, but a person spots them in a photo in
  seconds. That's validation check 3: it can't be scored automatically, so it's shown, not judged.

Use:
  import aerial
  path = aerial.site_photo(x, y, angle_deg, length_m)      # a cached PNG
"""

import os

import numpy as np

import place
import windrunner_strip_finder as w

CACHE_DIR = "validation_cache"
NAIP = "naip"
MARGIN_M = 400        # the photo shows this much ground beyond each runway end
OVERVIEW_LEVEL = 1    # NAIP's 0.3 m is far more than a screen shows; level 1 (1.2 m) reads 16x less data


def runway_corners(x, y, angle_deg, length_m, width_m=w.STRIP_WIDTH_M):
    """The 4 corners of the runway rectangle in UTM meters, in drawing order."""
    end_a, end_b, u = w.runway_ends(x, y, angle_deg, length_m)
    side = np.array([-u[1], u[0]]) * width_m / 2          # half the width, sideways
    return [end_a + side, end_b + side, end_b - side, end_a - side]


def site_photo(x, y, angle_deg, length_m):
    """Path to a PNG of the site's aerial photo with the runway outlined (downloaded once, then cached)."""
    path = os.path.join(place.path(CACHE_DIR), f"naip_{round(x)}_{round(y)}_{round(angle_deg)}_{round(length_m)}.png")
    if not os.path.exists(path):
        image, extent, crs, year = download(x, y, length_m)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        draw(image, extent, crs, year, runway_corners(x, y, angle_deg, length_m), path)
    return path


def download(x, y, length_m, margin_m=MARGIN_M, level=OVERVIEW_LEVEL):
    """The newest NAIP photo around (x, y): (RGB array, extent in the photo's CRS, that CRS, year)."""
    import planetary_computer
    import pystac_client
    import rioxarray
    from pyproj import Transformer
    from rioxarray.merge import merge_arrays
    half = length_m / 2 + margin_m
    to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
    lons, lats = to_lonlat.transform([x - half, x + half], [y - half, y + half])
    bbox = [min(lons), min(lats), max(lons), max(lats)]
    catalog = pystac_client.Client.open(w.STAC_URL, modifier=planetary_computer.sign_inplace)
    items = list(catalog.search(collections=[NAIP], bbox=bbox).item_collection())
    if not items:
        raise FileNotFoundError("no NAIP aerial photo covers this site")
    newest = max(i.datetime.year for i in items)
    files = [rioxarray.open_rasterio(i.assets["image"].href, overview_level=level)
             for i in items if i.datetime.year == newest]
    try:
        parts = [f.rio.clip_box(*bbox, crs="EPSG:4326") for f in files]   # a site can span two photo tiles
        photo = parts[0] if len(parts) == 1 else merge_arrays(parts)
        rgb = np.moveaxis(photo.values[:3], 0, -1)            # bands 1-3 are red, green, blue (4 is infrared)
        extent = [float(photo.x.min()), float(photo.x.max()), float(photo.y.min()), float(photo.y.max())]
        return rgb, extent, photo.rio.crs.to_string(), newest
    finally:
        for f in files:     # close the remote files, or GDAL complains when Python exits
            f.close()


def draw(image, extent, crs, year, corners, path):
    """Save the photo with the runway outline. The corners come in the screen's UTM grid; the photo may use
    another one (NAIP uses NAD83 UTM), so they're converted first."""
    import matplotlib.pyplot as plt
    from pyproj import Transformer
    to_photo = Transformer.from_crs(place.UTM_CRS, crs, always_xy=True)
    xs, ys = to_photo.transform([c[0] for c in corners], [c[1] for c in corners])
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.imshow(image, extent=extent)
    ax.plot(list(xs) + [xs[0]], list(ys) + [ys[0]], color="cyan", lw=2)
    ax.set_title(f"USDA NAIP aerial photo, {year}. Cyan: the {w.STRIP_WIDTH_M} m wide strip", fontsize=9)
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
