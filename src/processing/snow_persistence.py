"""Snow persistence trend analysis from MOD10A1 daily snow cover data."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import yaml


def load_thresholds():
    config_path = Path(__file__).parents[2] / "config" / "thresholds.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def compute_annual_snow_days(snow_df, ndsi_threshold=40, hydro_year_start=10):
    """Count snow-covered days per hydrological year.

    Hydrological year runs Oct 1 to Sep 30 (e.g., HY2001 = Oct 2000 - Sep 2001).

    Args:
        snow_df: DataFrame with columns 'date' and 'ndsi_snow_cover'
        ndsi_threshold: NDSI threshold for snow classification (MOD10A1 uses 0-100 scale)
        hydro_year_start: Start month of hydrological year (10 = October)

    Returns:
        DataFrame with columns: hydro_year, snow_days, total_days, snow_fraction
    """
    df = snow_df.copy()
    df["is_snow"] = df["ndsi_snow_cover"] >= ndsi_threshold

    # Assign hydrological year
    df["hydro_year"] = df["date"].dt.year
    df.loc[df["date"].dt.month >= hydro_year_start, "hydro_year"] += 1

    # Aggregate by hydrological year
    yearly = df.groupby("hydro_year").agg(
        snow_days=("is_snow", "sum"),
        total_days=("is_snow", "count"),
    ).reset_index()

    yearly["snow_fraction"] = yearly["snow_days"] / yearly["total_days"]

    # Filter out incomplete years
    # MOD10A1 often has ~50% valid observations (cloud/fill filtered out),
    # so 100 valid days per year is a reasonable minimum
    yearly = yearly[yearly["total_days"] >= 100].copy()

    return yearly


def fit_snow_trend(yearly_df):
    """Fit a linear regression to snow days vs year.

    Args:
        yearly_df: DataFrame with columns 'hydro_year' and 'snow_days'

    Returns:
        Dict with slope, intercept, r_squared, p_value, slope_per_decade,
        ci_lower, ci_upper (95% confidence interval on slope)
    """
    x = yearly_df["hydro_year"].values.astype(float)
    y = yearly_df["snow_days"].values.astype(float)

    result = stats.linregress(x, y)

    n = len(x)
    # 95% confidence interval on slope
    t_crit = stats.t.ppf(0.975, df=n - 2)
    se_slope = result.stderr
    ci_lower = result.slope - t_crit * se_slope
    ci_upper = result.slope + t_crit * se_slope

    return {
        "slope": round(result.slope, 4),
        "intercept": round(result.intercept, 2),
        "r_squared": round(result.rvalue ** 2, 4),
        "p_value": float(f"{result.pvalue:.2e}"),
        "slope_per_decade": round(result.slope * 10, 2),
        "ci_lower_per_decade": round(ci_lower * 10, 2),
        "ci_upper_per_decade": round(ci_upper * 10, 2),
        "n_years": n,
    }


def compute_monthly_trends(snow_df, ndsi_threshold=40):
    """Compute snow day trends broken down by month.

    Returns:
        Dict mapping month number to trend dict
    """
    df = snow_df.copy()
    df["is_snow"] = df["ndsi_snow_cover"] >= ndsi_threshold
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month

    monthly_trends = {}
    for month in range(1, 13):
        month_df = df[df["month"] == month]
        yearly_counts = month_df.groupby("year")["is_snow"].sum().reset_index()
        yearly_counts.columns = ["hydro_year", "snow_days"]

        if len(yearly_counts) >= 10:
            trend = fit_snow_trend(yearly_counts)
            monthly_trends[month] = trend
        else:
            monthly_trends[month] = None

    return monthly_trends


def analyze_snow_persistence(location_id, snow_df=None):
    """Full snow persistence analysis for a location.

    Args:
        location_id: Location identifier
        snow_df: DataFrame with MOD10A1 data (or None to load from file)

    Returns:
        Dict with annual data, trend, monthly breakdown
    """
    if snow_df is None:
        from src.acquisition.modis import load_snow_cover_data
        snow_df = load_snow_cover_data(location_id)

    config = load_thresholds()
    threshold = config["snow_persistence"]["modis_ndsi_threshold"]

    # Annual snow days
    yearly = compute_annual_snow_days(snow_df, ndsi_threshold=threshold)

    # Overall trend
    trend = fit_snow_trend(yearly)

    # Monthly breakdown
    monthly = compute_monthly_trends(snow_df, ndsi_threshold=threshold)

    return {
        "location_id": location_id,
        "annual_snow_days": yearly.to_dict("records"),
        "trend": trend,
        "monthly_trends": monthly,
        "mean_snow_days": round(yearly["snow_days"].mean(), 1),
        "data_period": f"{int(yearly['hydro_year'].min())}-{int(yearly['hydro_year'].max())}",
    }
