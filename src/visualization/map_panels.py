"""Side-by-side geospatial map panels for multi-location comparison."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def create_location_overview_map(locations_config, output_path=None):
    """Create an overview map showing all three analysis locations.

    Args:
        locations_config: Dict from locations.yaml
        output_path: Optional output path

    Returns:
        matplotlib Figure
    """
    fig, ax = plt.subplots(figsize=(10, 8))

    # Simple scatter plot of locations on approximate Alpine coordinates
    for loc_id, loc in locations_config.items():
        ax.scatter(loc["longitude"], loc["latitude"], s=200, zorder=5,
                   edgecolors="black", linewidth=1.5)
        ax.annotate(loc["name"], (loc["longitude"], loc["latitude"]),
                    textcoords="offset points", xytext=(10, 10),
                    fontsize=11, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))

    # Set map extent to cover the Alps
    ax.set_xlim(5.5, 12.5)
    ax.set_ylim(45, 48.5)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("Ghost Landscapes — Analysis Locations", fontsize=14, fontweight="bold")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig


def create_ndsi_threshold_sensitivity_panel(ndsi_array, thresholds=(0.3, 0.4, 0.5),
                                             extent=None, location_name="", output_path=None):
    """Create a panel showing NDSI classification at different thresholds.

    Args:
        ndsi_array: 2D NDSI array
        thresholds: Tuple of thresholds to visualize
        extent: Map extent [west, east, south, north]
        location_name: Location name for title
        output_path: Optional output path

    Returns:
        matplotlib Figure
    """
    n = len(thresholds)
    fig, axes = plt.subplots(1, n, figsize=(6 * n, 6))
    if n == 1:
        axes = [axes]

    for ax, t in zip(axes, thresholds):
        binary = np.where(np.isnan(ndsi_array), np.nan, (ndsi_array > t).astype(float))
        im_kwargs = {"cmap": "Blues", "vmin": 0, "vmax": 1}
        if extent:
            im_kwargs["extent"] = extent
        ax.imshow(binary, **im_kwargs)
        ax.set_title(f"NDSI > {t}", fontsize=12)
        ax.set_xlabel("Longitude")

        # Count pixels
        valid = binary[~np.isnan(binary)]
        ice_frac = valid.mean() if len(valid) > 0 else 0
        ax.text(0.02, 0.02, f"Ice fraction: {ice_frac:.1%}",
                transform=ax.transAxes, fontsize=9,
                bbox=dict(boxstyle="round", facecolor="white", alpha=0.8))

    fig.suptitle(f"NDSI Threshold Sensitivity — {location_name}", fontsize=14, fontweight="bold")
    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig
