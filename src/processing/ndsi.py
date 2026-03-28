"""NDSI (Normalized Difference Snow Index) computation from Sentinel-2 bands."""

from pathlib import Path

import numpy as np
import rasterio
from scipy.ndimage import zoom


def compute_ndsi(green_path, swir_path, scl_path=None, output_path=None):
    """Compute NDSI from Sentinel-2 B03 (Green) and B11 (SWIR 1610nm).

    NDSI = (B03 - B11) / (B03 + B11)

    B03 is 10m resolution, B11 is 20m. We downsample B03 to 20m to avoid
    introducing artificial detail.

    Args:
        green_path: Path to B03 GeoTIFF
        swir_path: Path to B11 GeoTIFF
        scl_path: Optional path to SCL band for cloud masking
        output_path: Optional output path for NDSI GeoTIFF

    Returns:
        Tuple of (ndsi_array, profile) where profile is rasterio metadata
    """
    with rasterio.open(swir_path) as swir_src:
        swir = swir_src.read(1).astype(np.float32)
        profile = swir_src.profile.copy()

    with rasterio.open(green_path) as green_src:
        green = green_src.read(1).astype(np.float32)

    # Downsample B03 (10m) to match B11 (20m) if shapes differ
    if green.shape != swir.shape:
        scale_y = swir.shape[0] / green.shape[0]
        scale_x = swir.shape[1] / green.shape[1]
        green = zoom(green, (scale_y, scale_x), order=1)

    # Compute NDSI, handling division by zero
    denominator = green + swir
    ndsi = np.where(denominator != 0, (green - swir) / denominator, 0)
    ndsi = ndsi.astype(np.float32)

    # Apply cloud mask if provided
    if scl_path:
        from src.processing.cloud_mask import apply_cloud_mask
        ndsi = apply_cloud_mask(ndsi, scl_path)

    # Save if output path provided
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        profile.update(dtype=np.float32, count=1, nodata=np.nan)
        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(ndsi, 1)

    return ndsi, profile


def compute_ndsi_for_location(location_id, data_dir=None, output_dir=None):
    """Compute NDSI for all downloaded scenes of a location.

    Returns:
        List of dicts with date, ndsi_path, stats
    """
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "raw" / "sentinel2" / location_id
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "processed" / "ndsi" / location_id

    data_dir = Path(data_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Find all B03 files and match with B11 and SCL
    b03_files = sorted(data_dir.glob(f"{location_id}_*_B03.tif"))

    results = []
    for b03_path in b03_files:
        # Extract date by removing location_id prefix and _B03 suffix
        date_str = b03_path.stem.replace(f"{location_id}_", "", 1).replace("_B03", "")
        b11_path = data_dir / f"{location_id}_{date_str}_B11.tif"
        scl_path = data_dir / f"{location_id}_{date_str}_SCL.tif"

        if not b11_path.exists():
            continue

        ndsi_path = output_dir / f"{location_id}_{date_str}_NDSI.tif"

        ndsi, profile = compute_ndsi(
            str(b03_path),
            str(b11_path),
            str(scl_path) if scl_path.exists() else None,
            str(ndsi_path),
        )

        valid = ndsi[~np.isnan(ndsi)]
        results.append({
            "date": date_str,
            "ndsi_path": str(ndsi_path),
            "mean_ndsi": float(np.mean(valid)) if len(valid) > 0 else None,
            "snow_fraction_04": float((valid > 0.4).mean()) if len(valid) > 0 else None,
        })

    return results


def threshold_sensitivity(ndsi_array, thresholds=(0.3, 0.4, 0.5)):
    """Compute snow/ice area at multiple NDSI thresholds.

    Args:
        ndsi_array: 2D NDSI array (with NaN for masked pixels)
        thresholds: Tuple of threshold values to test

    Returns:
        Dict mapping threshold to pixel count above threshold
    """
    valid = ndsi_array[~np.isnan(ndsi_array)]
    total_valid = len(valid)

    results = {}
    for t in thresholds:
        above = (valid > t).sum()
        results[t] = {
            "pixels_above": int(above),
            "fraction": float(above / total_valid) if total_valid > 0 else 0,
        }

    return results
