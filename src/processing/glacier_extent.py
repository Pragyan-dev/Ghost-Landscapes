"""Glacier extent change detection from NDSI rasters and RGI baseline."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape
import yaml


def load_thresholds():
    config_path = Path(__file__).parents[2] / "config" / "thresholds.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def ndsi_to_glacier_polygon(ndsi_path, threshold=0.4, min_area_pixels=50):
    """Convert NDSI raster to glacier extent polygon.

    Args:
        ndsi_path: Path to NDSI GeoTIFF
        threshold: NDSI threshold for snow/ice classification
        min_area_pixels: Minimum contiguous pixels to keep (noise filter)

    Returns:
        GeoDataFrame with glacier extent polygons
    """
    with rasterio.open(ndsi_path) as src:
        ndsi = src.read(1)
        transform = src.transform
        crs = src.crs
        pixel_area_m2 = abs(transform[0] * transform[4])

    # Binary mask: snow/ice where NDSI > threshold and not NaN
    binary = np.where(np.isnan(ndsi), 0, (ndsi > threshold).astype(np.uint8))

    # Polygonize
    polygons = []
    values = []
    for geom, val in shapes(binary, transform=transform):
        if val == 1:
            poly = shape(geom)
            # Filter small fragments
            area_pixels = poly.area / (abs(transform[0]) * abs(transform[4]))
            if area_pixels >= min_area_pixels:
                polygons.append(poly)
                values.append(val)

    if not polygons:
        return gpd.GeoDataFrame(columns=["geometry", "area_km2"], crs=crs)

    gdf = gpd.GeoDataFrame({"geometry": polygons}, crs=crs)

    # Compute area in km² (project to equal-area CRS)
    gdf_projected = gdf.to_crs("EPSG:3035")  # ETRS89-LAEA Europe
    gdf["area_km2"] = gdf_projected.geometry.area / 1e6

    return gdf


def compute_glacier_area_change(location_id, rgi_baseline_gdf, ndsi_dir=None, thresholds=None):
    """Compute glacier area change over time relative to RGI baseline.

    Args:
        location_id: Location identifier
        rgi_baseline_gdf: GeoDataFrame with RGI baseline glacier polygon(s)
        ndsi_dir: Directory containing NDSI GeoTIFFs
        thresholds: List of NDSI thresholds for sensitivity analysis

    Returns:
        Dict with yearly areas and change statistics
    """
    if ndsi_dir is None:
        ndsi_dir = Path(__file__).parents[2] / "data" / "processed" / "ndsi" / location_id
    ndsi_dir = Path(ndsi_dir)

    if thresholds is None:
        config = load_thresholds()
        thresholds = config["ndsi"]["sensitivity"]

    # Compute RGI baseline area
    rgi_projected = rgi_baseline_gdf.to_crs("EPSG:3035")
    baseline_area_km2 = rgi_projected.geometry.area.sum() / 1e6

    # Process each NDSI raster
    ndsi_files = sorted(ndsi_dir.glob(f"{location_id}_*_NDSI.tif"))
    yearly_data = {}

    for ndsi_path in ndsi_files:
        # Extract date by removing location_id prefix and _NDSI suffix
        date_str = ndsi_path.stem.replace(f"{location_id}_", "", 1).replace("_NDSI", "")
        year = int(date_str[:4])

        areas = {}
        for t in thresholds:
            gdf = ndsi_to_glacier_polygon(str(ndsi_path), threshold=t)

            # Clip to RGI vicinity (buffer by 2km to allow for expansion)
            if not gdf.empty and not rgi_baseline_gdf.empty:
                rgi_buffered = rgi_baseline_gdf.to_crs(gdf.crs).buffer(0.02)  # ~2km buffer
                rgi_union = rgi_buffered.union_all()
                gdf = gdf[gdf.intersects(rgi_union)]

            areas[t] = gdf["area_km2"].sum() if not gdf.empty else 0.0

        yearly_data[year] = {
            "date": date_str,
            "areas_by_threshold": areas,
            "primary_area_km2": areas.get(0.4, 0.0),
        }

    # Compute change statistics
    years = sorted(yearly_data.keys())
    if years:
        latest_area = yearly_data[years[-1]]["primary_area_km2"]
        absolute_change = latest_area - baseline_area_km2
        percent_change = (absolute_change / baseline_area_km2 * 100) if baseline_area_km2 > 0 else 0
    else:
        absolute_change = 0
        percent_change = 0

    return {
        "location_id": location_id,
        "baseline_area_km2": baseline_area_km2,
        "baseline_source": "RGI 7.0 (~2000)",
        "yearly_data": yearly_data,
        "absolute_change_km2": round(absolute_change, 3),
        "percent_change": round(percent_change, 1),
        "thresholds_tested": thresholds,
    }


def compute_area_time_series(change_data):
    """Extract a simple time series from change data for plotting.

    Returns:
        Tuple of (years, areas_primary, areas_low, areas_high) arrays
    """
    yearly = change_data["yearly_data"]
    thresholds = change_data["thresholds_tested"]
    t_low, t_primary, t_high = min(thresholds), 0.4, max(thresholds)

    years = sorted(yearly.keys())
    areas_primary = [yearly[y]["areas_by_threshold"].get(t_primary, 0) for y in years]
    areas_low = [yearly[y]["areas_by_threshold"].get(t_low, 0) for y in years]
    areas_high = [yearly[y]["areas_by_threshold"].get(t_high, 0) for y in years]

    return (
        np.array(years),
        np.array(areas_primary),
        np.array(areas_low),
        np.array(areas_high),
    )
