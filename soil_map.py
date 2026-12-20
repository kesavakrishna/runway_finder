"""
The soil map the screen searches with: for every 30 m square, does its soil flood?

Flat, open land is often flat BECAUSE it's a river bottom, so a search for flat ground alone walks straight
into them: all 7 sites the screen first found in Iowa were on soil that floods. This layer lets the screen
look for dry ground in the first place. soil.py still checks every site afterwards, with a newer copy of the
survey that also says how often the ground ponds (this copy can't).

A square is wet if its soil floods in at least 5% of years, or is a lake bed. Squares the survey couldn't
rate count as dry here; soil.py flags those.

Data: gNATSGO, USDA's soil survey as one national 30 m map (July 2020), from Microsoft's Planetary Computer.
"""

import os

import numpy as np

import place

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SOIL_IDS = "gnatsgo-rasters"                # the map: each square holds its soil's ID number
SOIL_TABLES = "gnatsgo-tables"              # what USDA knows about each ID
FLOODING_TABLE = "gnatsgo/july2020/parquet/muaggatt.parquet"
FLOODING_COLUMNS = ["mukey", "muname", "flodfreqdcd"]          # ID, name, how often it floods

# USDA's classes: "Occasional" is a 5-50% chance of a flood in any year, "Frequent" is more than 50%.
# "Rare" (under 5%) isn't counted as wet.
FLOODS = {"Occasional", "Frequent", "Very frequent"}
LAKE_BEDS = {"Playas", "Water"}             # always wet: some counties leave these unrated


def short_name(name):
    """"Weld silt loam, 0 to 3 percent slopes" -> "Weld silt loam"."""
    return " ".join(name.split(",")[0].split())        # some names have double spaces


def load(xs, ys):
    """True for every wet square of the grid (its column and row coordinates), cached in the place's folder."""
    path = place.path("soil_map.npz")
    if os.path.exists(path):
        with np.load(path) as z:
            if np.array_equal(z["xs"], xs) and np.array_equal(z["ys"], ys):
                return z["wet"]
    wet = np.isin(download_soil_ids(xs, ys), wet_soil_ids())
    np.savez_compressed(path, wet=wet, xs=xs, ys=ys)
    print("Saved", path)
    return wet


def open_catalog():
    import planetary_computer
    import pystac_client
    return pystac_client.Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)


def download_soil_ids(xs, ys):
    """The soil ID of every square, on exactly the screen's grid."""
    from affine import Affine
    from odc.geo.geobox import GeoBox
    from odc.stac import load as stac_load
    size = xs[1] - xs[0]
    top_left = Affine(size, 0, xs[0] - size / 2, 0, -size, ys[0] + size / 2)     # xs and ys are square centers
    grid = GeoBox((len(ys), len(xs)), top_left, place.UTM_CRS)
    tiles = open_catalog().search(collections=[SOIL_IDS], bbox=place.BBOX).item_collection()
    soils = stac_load(tiles, bands=["mukey"], geobox=grid, groupby="solar_day", resampling="nearest")
    return soils["mukey"].isel(time=0).values


def wet_soil_ids():
    """The IDs of every wet soil in the US, worked out once and shared by all places."""
    path = os.path.join(place.SHARED_CACHE, "wet_soil_ids.npy")
    if not os.path.exists(path):
        ids = find_wet_ids(download_flooding())
        os.makedirs(place.SHARED_CACHE, exist_ok=True)
        np.save(path, ids)
    return np.load(path)


def find_wet_ids(table):
    """The IDs in the flooding table whose soil floods or is a lake bed."""
    lake_bed = table["muname"].fillna("").map(short_name).isin(LAKE_BEDS)
    return table.loc[table["flodfreqdcd"].isin(FLOODS) | lake_bed, "mukey"].astype(int).to_numpy()


def download_flooding():
    """USDA's table with one row per soil ID in the country (about 13 MB)."""
    import pyarrow.dataset
    from pyarrow.fs import AzureFileSystem
    asset = open_catalog().get_collection(SOIL_TABLES).get_item("muaggatt").assets["data"]
    access = asset.extra_fields["table:storage_options"]
    files = AzureFileSystem(access["account_name"], sas_token="?" + access["credential"])
    # The folder also holds index files that aren't tables; exclude_invalid_files skips them.
    table = pyarrow.dataset.dataset(FLOODING_TABLE, filesystem=files, format="parquet",
                                    exclude_invalid_files=True)
    return table.to_table(columns=FLOODING_COLUMNS).to_pandas()
