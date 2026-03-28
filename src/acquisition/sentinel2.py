"""Sentinel-2 L2A data acquisition via Microsoft Planetary Computer STAC API."""

import os
from pathlib import Path

import planetary_computer
import pystac_client
import rasterio
from rasterio.windows import from_bounds
import numpy as np
import yaml


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def get_catalog():
    return pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )


def search_scenes(location_id, year=None, max_cloud_cover=30):
    """Search for Sentinel-2 scenes over a location.

    Args:
        location_id: Key from locations.yaml (e.g., 'mer_de_glace')
        year: Specific year to search, or None for full range
        max_cloud_cover: Maximum cloud cover percentage

    Returns:
        List of STAC items sorted by cloud cover (ascending)
    """
    config = load_config()
    loc = config["locations"][location_id]
    bbox = loc["bbox"]

    if year:
        date_range = f"{year}-07-01/{year}-09-30"
    else:
        s2_config = config["sentinel2"]
        date_range = f"{s2_config['date_range'][0]}/{s2_config['date_range'][1]}"

    catalog = get_catalog()
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox,
        datetime=date_range,
        query={"eo:cloud_cover": {"lt": max_cloud_cover}},
    )

    items = list(search.items())
    items.sort(key=lambda x: x.properties.get("eo:cloud_cover", 100))
    return items


def download_bands(item, location_id, bands=("B03", "B11", "SCL"), output_dir=None):
    """Download specific bands from a Sentinel-2 scene, cropped to location bbox.

    Args:
        item: STAC item
        location_id: Key from locations.yaml
        bands: Tuple of band names to download
        output_dir: Output directory (defaults to data/raw/sentinel2/{location_id}/)

    Returns:
        Dict mapping band name to output file path
    """
    config = load_config()
    loc = config["locations"][location_id]
    bbox = loc["bbox"]

    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "sentinel2" / location_id
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    scene_date = item.datetime.strftime("%Y%m%d")
    output_paths = {}

    for band in bands:
        output_path = output_dir / f"{location_id}_{scene_date}_{band}.tif"

        if output_path.exists():
            output_paths[band] = output_path
            continue

        href = planetary_computer.sign(item.assets[band].href)

        from rasterio.warp import transform_bounds
        
        with rasterio.open(href) as src:
            # Transform bbox from EPSG:4326 to the image's native CRS
            proj_bbox = transform_bounds('EPSG:4326', src.crs, *bbox)
            
            window = from_bounds(*proj_bbox, transform=src.transform)
            
            # Ensure window is valid
            if window.width <= 0 or window.height <= 0:
                print(f"Warning: Computed 0x0 window for {location_id} {band}")
                continue
                
            data = src.read(1, window=window)
            transform = src.window_transform(window)

            profile = src.profile.copy()
            profile.update(
                width=data.shape[1],
                height=data.shape[0],
                transform=transform,
                count=1,
            )

            with rasterio.open(output_path, "w", **profile) as dst:
                dst.write(data, 1)

        output_paths[band] = output_path

    return output_paths


def get_best_scene_per_year(location_id, years=None, max_cloud_cover=30):
    """Get the best (lowest cloud cover) summer scene for each year.

    Args:
        location_id: Key from locations.yaml
        years: List of years, or None for 2016-2025
        max_cloud_cover: Maximum cloud cover percentage

    Returns:
        Dict mapping year to best STAC item (or None if no scene found)
    """
    if years is None:
        years = list(range(2016, 2026))

    best_scenes = {}
    for year in years:
        items = search_scenes(location_id, year=year, max_cloud_cover=max_cloud_cover)
        best_scenes[year] = items[0] if items else None

    return best_scenes


def download_all_locations(years=None):
    """Download best summer scenes for all locations across all years.

    Returns:
        Dict with acquisition metadata (scenes found, discarded, downloaded)
    """
    config = load_config()
    metadata = {}

    for loc_id in config["locations"]:
        best = get_best_scene_per_year(loc_id, years=years)
        loc_meta = {"scenes_found": 0, "scenes_downloaded": 0, "years_missing": []}

        for year, item in best.items():
            if item is None:
                loc_meta["years_missing"].append(year)
                continue
            loc_meta["scenes_found"] += 1
            download_bands(item, loc_id)
            loc_meta["scenes_downloaded"] += 1

        metadata[loc_id] = loc_meta

    return metadata
