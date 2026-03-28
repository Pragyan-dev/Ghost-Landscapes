"""Time-series trend plots for snow persistence and climate data."""

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from scipy import stats


PLOT_STYLE = {
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "figure.facecolor": "white",
    "axes.facecolor": "#f8f9fa",
    "axes.grid": True,
    "grid.alpha": 0.3,
}


def apply_style():
    plt.rcParams.update(PLOT_STYLE)


def plot_snow_persistence_trend(yearly_data, trend, location_name, output_path=None):
    """Plot annual snow days with linear regression and confidence band.

    Args:
        yearly_data: List of dicts with hydro_year, snow_days
        trend: Dict with slope, intercept, r_squared, ci bounds
        location_name: Location name for title
        output_path: Optional output path for PNG

    Returns:
        matplotlib Figure
    """
    apply_style()

    years = np.array([d["hydro_year"] for d in yearly_data])
    snow_days = np.array([d["snow_days"] for d in yearly_data])

    fig, ax = plt.subplots(figsize=(12, 6))

    # Scatter plot of actual data
    ax.scatter(years, snow_days, color="#2196F3", s=40, zorder=5, label="Observed snow days")

    # Regression line
    x_fit = np.linspace(years.min(), years.max(), 100)
    y_fit = trend["intercept"] + trend["slope"] * x_fit
    ax.plot(x_fit, y_fit, color="#F44336", linewidth=2, label="Linear trend")

    # Confidence band (using CI on slope)
    ci_low_slope = trend["ci_lower_per_decade"] / 10  # Convert back from per-decade
    ci_high_slope = trend["ci_upper_per_decade"] / 10
    y_low = trend["intercept"] + ci_low_slope * x_fit
    y_high = trend["intercept"] + ci_high_slope * x_fit
    ax.fill_between(x_fit, y_low, y_high, color="#F44336", alpha=0.1, label="95% CI")

    # Annotations
    ax.set_xlabel("Hydrological Year")
    ax.set_ylabel("Snow Days per Year")
    ax.set_title(f"Snow Persistence Trend — {location_name}", fontweight="bold")

    trend_text = (
        f"Trend: {trend['slope_per_decade']:+.1f} days/decade\n"
        f"R² = {trend['r_squared']:.3f}\n"
        f"95% CI: [{trend['ci_lower_per_decade']:+.1f}, {trend['ci_upper_per_decade']:+.1f}] days/decade"
    )
    ax.text(0.02, 0.02, trend_text, transform=ax.transAxes, fontsize=10,
            verticalalignment="bottom", bbox=dict(boxstyle="round,pad=0.5", facecolor="white", alpha=0.8))

    ax.legend(loc="upper right")
    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig


def plot_temperature_trend(annual_data, trend, location_name, output_path=None):
    """Plot annual mean temperature with linear regression.

    Args:
        annual_data: List of dicts with year, annual_mean
        trend: Dict with slope_per_decade, r_squared, etc.
        location_name: Location name for title
        output_path: Optional output path

    Returns:
        matplotlib Figure
    """
    apply_style()

    years = np.array([d["year"] for d in annual_data])
    temps = np.array([d["annual_mean"] for d in annual_data])

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.plot(years, temps, color="#666", linewidth=0.8, alpha=0.5)
    ax.scatter(years, temps, color="#FF9800", s=30, zorder=5, label="Annual mean temperature")

    # Regression line
    x_fit = np.linspace(years.min(), years.max(), 100)
    y_fit = trend["intercept"] + (trend["slope_per_decade"] / 10) * x_fit
    ax.plot(x_fit, y_fit, color="#F44336", linewidth=2, label="Linear trend")

    ax.set_xlabel("Year")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title(f"Annual Mean Temperature Trend — {location_name}", fontweight="bold")

    trend_text = (
        f"Trend: {trend['slope_per_decade']:+.3f} °C/decade\n"
        f"R² = {trend['r_squared']:.3f}\n"
        f"Period: {trend.get('period', '')}"
    )
    ax.text(0.02, 0.98, trend_text, transform=ax.transAxes, fontsize=10,
            verticalalignment="top", bbox=dict(boxstyle="round,pad=0.5", facecolor="white", alpha=0.8))

    ax.legend(loc="lower right")
    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig


def plot_glacier_area_timeseries(years, areas_primary, areas_low, areas_high,
                                  baseline_area, location_name, output_path=None):
    """Plot glacier area time series with uncertainty band.

    Args:
        years: Array of years
        areas_primary: Array of areas at threshold 0.4
        areas_low: Array of areas at threshold 0.3 (upper bound of ice)
        areas_high: Array of areas at threshold 0.5 (lower bound of ice)
        baseline_area: RGI baseline area in km²
        location_name: Location name for title
        output_path: Optional output path

    Returns:
        matplotlib Figure
    """
    apply_style()

    fig, ax = plt.subplots(figsize=(12, 6))

    # Uncertainty band
    ax.fill_between(years, areas_high, areas_low, color="#2196F3", alpha=0.2,
                    label="NDSI threshold range (0.3-0.5)")

    # Primary line
    ax.plot(years, areas_primary, color="#2196F3", linewidth=2, marker="o",
            markersize=6, label="Glacier area (NDSI > 0.4)")

    # Baseline
    ax.axhline(y=baseline_area, color="#F44336", linewidth=2, linestyle="--",
               label=f"RGI baseline (~2000): {baseline_area:.2f} km²")

    ax.set_xlabel("Year")
    ax.set_ylabel("Glacier Area (km²)")
    ax.set_title(f"Glacier Extent Change — {location_name}", fontweight="bold")
    ax.legend(loc="best")

    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig
