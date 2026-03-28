"""Sentinel-2 SCL-based cloud masking."""

from pathlib import Path

import numpy as np
import rasterio
import yaml


# SCL class values to exclude
# 3: Cloud Shadow, 8: Cloud Medium Probability, 9: Cloud High Probability,
# 10: Thin Cirrus, 11: Snow/Ice (optional — we keep snow for NDSI)
CLOUD_CLASSES = {3, 8, 9, 10}


def load_thresholds():
    config_path = Path(__file__).parents[2] / "config" / "thresholds.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def create_cloud_mask(scl_path):
    """Create a binary cloud mask from a Sentinel-2 SCL band.

    Args:
        scl_path: Path to SCL GeoTIFF

    Returns:
        Tuple of (mask_array, valid_fraction) where mask is True for valid pixels
    """
    with rasterio.open(scl_path) as src:
        scl = src.read(1)

    # Valid pixels = not in CLOUD_CLASSES
    valid_mask = np.ones_like(scl, dtype=bool)
    for cls in CLOUD_CLASSES:
        valid_mask &= (scl != cls)

    total_pixels = scl.size
    valid_pixels = valid_mask.sum()
    valid_fraction = valid_pixels / total_pixels if total_pixels > 0 else 0

    return valid_mask, valid_fraction


def filter_scenes_by_cloud_cover(scene_dir, min_valid_fraction=0.70):
    """Filter downloaded Sentinel-2 scenes by cloud cover.

    Args:
        scene_dir: Directory containing SCL GeoTIFFs
        min_valid_fraction: Minimum fraction of valid (cloud-free) pixels

    Returns:
        Dict with 'accepted' and 'rejected' lists of scene dates, plus stats
    """
    scene_dir = Path(scene_dir)
    scl_files = sorted(scene_dir.glob("*_SCL.tif"))

    accepted = []
    rejected = []

    for scl_path in scl_files:
        # Extract date from filename pattern: {location}_{YYYYMMDD}_SCL.tif
        parts = scl_path.stem.split("_")
        date_str = parts[1] if len(parts) >= 3 else scl_path.stem

        _, valid_fraction = create_cloud_mask(scl_path)

        info = {
            "date": date_str,
            "scl_path": str(scl_path),
            "valid_fraction": round(valid_fraction, 3),
        }

        if valid_fraction >= min_valid_fraction:
            accepted.append(info)
        else:
            rejected.append(info)

    stats = {
        "total_scenes": len(scl_files),
        "accepted": len(accepted),
        "rejected": len(rejected),
        "rejection_rate": round(len(rejected) / max(len(scl_files), 1), 3),
    }

    return {"accepted": accepted, "rejected": rejected, "stats": stats}


def apply_cloud_mask(data_array, scl_path, nodata=np.nan):
    """Apply cloud mask to a data array, setting cloudy pixels to nodata.

    Args:
        data_array: 2D numpy array (e.g., NDSI values)
        scl_path: Path to corresponding SCL GeoTIFF
        nodata: Value to assign to masked pixels

    Returns:
        Masked data array (copy)
    """
    mask, _ = create_cloud_mask(scl_path)

    # Resample mask if shapes differ (SCL is 20m, data might be 10m or 20m)
    if mask.shape != data_array.shape:
        from scipy.ndimage import zoom
        scale_y = data_array.shape[0] / mask.shape[0]
        scale_x = data_array.shape[1] / mask.shape[1]
        mask = zoom(mask.astype(float), (scale_y, scale_x), order=0) > 0.5

    result = data_array.astype(float).copy()
    result[~mask] = nodata
    return result
