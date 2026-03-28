"""Ghost overlay visualization — historical vs. current glacier extent."""

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import rasterio
import geopandas as gpd


def create_ghost_overlay(ndsi_path, rgi_gdf, output_path=None, title=None, ndsi_threshold=0.4):
    """Create a ghost overlay figure showing RGI baseline over current NDSI extent.

    Args:
        ndsi_path: Path to current NDSI GeoTIFF
        rgi_gdf: GeoDataFrame with RGI baseline glacier polygon(s)
        output_path: Optional output path for PNG
        title: Figure title
        ndsi_threshold: NDSI threshold for current ice classification

    Returns:
        matplotlib Figure
    """
    with rasterio.open(ndsi_path) as src:
        ndsi = src.read(1)
        extent = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
        crs = src.crs

    # Reproject RGI to match raster CRS
    rgi_reprojected = rgi_gdf.to_crs(crs)

    fig, ax = plt.subplots(1, 1, figsize=(10, 8))

    # Show current NDSI as blue-white colormap
    current_ice = np.where(np.isnan(ndsi), 0, (ndsi > ndsi_threshold).astype(float))
    ax.imshow(current_ice, extent=extent, cmap="Blues", alpha=0.7, vmin=0, vmax=1)

    # Overlay RGI baseline as red outline
    rgi_reprojected.boundary.plot(ax=ax, color="red", linewidth=2)

    # Semi-transparent fill for historical extent
    rgi_reprojected.plot(ax=ax, color="red", alpha=0.15)

    # Legend
    current_patch = mpatches.Patch(color="steelblue", alpha=0.7, label="Current extent (Sentinel-2)")
    baseline_patch = mpatches.Patch(facecolor="red", alpha=0.15, edgecolor="red",
                                     linewidth=2, label="RGI baseline (~2000)")
    ax.legend(handles=[current_patch, baseline_patch], loc="upper right", fontsize=10)

    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    if title:
        ax.set_title(title, fontsize=14, fontweight="bold")

    plt.tight_layout()

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig


def create_side_by_side(ndsi_early_path, ndsi_late_path, rgi_gdf, output_path=None,
                         title=None, ndsi_threshold=0.4):
    """Create a side-by-side comparison of earliest and latest glacier extent.

    Args:
        ndsi_early_path: Path to earliest NDSI GeoTIFF
        ndsi_late_path: Path to latest NDSI GeoTIFF
        rgi_gdf: GeoDataFrame with RGI baseline
        output_path: Optional output path
        title: Figure title

    Returns:
        matplotlib Figure
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))

    for ax, ndsi_path, label in [(ax1, ndsi_early_path, "Earliest"), (ax2, ndsi_late_path, "Latest")]:
        with rasterio.open(ndsi_path) as src:
            ndsi = src.read(1)
            extent = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
            crs = src.crs

        current_ice = np.where(np.isnan(ndsi), 0, (ndsi > ndsi_threshold).astype(float))
        ax.imshow(current_ice, extent=extent, cmap="Blues", alpha=0.7, vmin=0, vmax=1)

        rgi_reprojected = rgi_gdf.to_crs(crs)
        rgi_reprojected.boundary.plot(ax=ax, color="red", linewidth=1.5)

        # Extract date from filename (find 8-digit date string)
        import re
        date_match = re.search(r'(\d{8})', Path(ndsi_path).stem)
        date_str = date_match.group(1) if date_match else "unknown"
        ax.set_title(f"{label} ({date_str[:4]})", fontsize=12)
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")

    if title:
        fig.suptitle(title, fontsize=14, fontweight="bold", y=1.02)

    plt.tight_layout()

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig


def export_ghost_images(ndsi_path, rgi_gdf, output_dir, location_id, ndsi_threshold=0.4):
    """Export separate baseline and current images for the web ghost slider.

    Args:
        ndsi_path: Path to latest NDSI GeoTIFF
        rgi_gdf: GeoDataFrame with RGI baseline
        output_dir: Directory for output PNGs
        location_id: Location identifier

    Returns:
        Tuple of (baseline_path, current_path)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with rasterio.open(ndsi_path) as src:
        ndsi = src.read(1)
        extent = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
        crs = src.crs

    # Baseline image (RGI extent)
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))
    rgi_reprojected = rgi_gdf.to_crs(crs)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    rgi_reprojected.plot(ax=ax, color="steelblue", alpha=0.8)
    ax.set_axis_off()
    baseline_path = output_dir / f"ghost_{location_id}_baseline.png"
    fig.savefig(baseline_path, dpi=150, bbox_inches="tight", transparent=True, pad_inches=0)
    plt.close(fig)

    # Current image (NDSI extent)
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))
    current_ice = np.where(np.isnan(ndsi), 0, (ndsi > ndsi_threshold).astype(float))
    ax.imshow(current_ice, extent=extent, cmap="Blues", alpha=0.8, vmin=0, vmax=1)
    ax.set_axis_off()
    current_path = output_dir / f"ghost_{location_id}_current.png"
    fig.savefig(current_path, dpi=150, bbox_inches="tight", transparent=True, pad_inches=0)
    plt.close(fig)

    return baseline_path, current_path
