"""Climate trend analysis from ECA&D ground station data."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import yaml


def load_thresholds():
    config_path = Path(__file__).parents[2] / "config" / "thresholds.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def compute_annual_means(daily_df):
    """Compute annual mean values from daily data.

    Args:
        daily_df: DataFrame with columns 'date' and 'value'

    Returns:
        DataFrame with columns: year, annual_mean, count
    """
    df = daily_df.copy()
    df["year"] = df["date"].dt.year

    annual = df.groupby("year").agg(
        annual_mean=("value", "mean"),
        count=("value", "count"),
    ).reset_index()

    # Require at least 330 days of data per year
    annual = annual[annual["count"] >= 330].copy()

    return annual


def compute_seasonal_means(daily_df):
    """Compute seasonal mean values (DJF winter, JJA summer).

    Args:
        daily_df: DataFrame with columns 'date' and 'value'

    Returns:
        Dict with 'DJF' and 'JJA' DataFrames (year, seasonal_mean)
    """
    df = daily_df.copy()
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year

    # DJF: Dec of previous year + Jan/Feb of current year
    df["season_year"] = df["year"]
    df.loc[df["month"] == 12, "season_year"] += 1

    djf = df[df["month"].isin([12, 1, 2])].groupby("season_year").agg(
        seasonal_mean=("value", "mean"),
        count=("value", "count"),
    ).reset_index().rename(columns={"season_year": "year"})
    djf = djf[djf["count"] >= 75]  # ~82 days in DJF

    jja = df[df["month"].isin([6, 7, 8])].groupby("year").agg(
        seasonal_mean=("value", "mean"),
        count=("value", "count"),
    ).reset_index()
    jja = jja[jja["count"] >= 75]  # ~92 days in JJA

    return {"DJF": djf, "JJA": jja}


def fit_trend(yearly_df, value_col="annual_mean"):
    """Fit a linear regression to annual values.

    Args:
        yearly_df: DataFrame with 'year' and value column
        value_col: Name of the value column

    Returns:
        Dict with slope_per_decade, r_squared, p_value, confidence interval
    """
    x = yearly_df["year"].values.astype(float)
    y = yearly_df[value_col].values.astype(float)

    result = stats.linregress(x, y)
    n = len(x)
    t_crit = stats.t.ppf(0.975, df=n - 2)

    return {
        "slope_per_decade": round(result.slope * 10, 4),
        "intercept": round(result.intercept, 3),
        "r_squared": round(result.rvalue ** 2, 4),
        "p_value": float(f"{result.pvalue:.2e}"),
        "ci_lower_per_decade": round((result.slope - t_crit * result.stderr) * 10, 4),
        "ci_upper_per_decade": round((result.slope + t_crit * result.stderr) * 10, 4),
        "n_years": n,
        "period": f"{int(x.min())}-{int(x.max())}",
    }


def analyze_temperature(temp_df):
    """Full temperature trend analysis.

    Args:
        temp_df: DataFrame with columns 'date' and 'value' (°C)

    Returns:
        Dict with annual trend, seasonal trends, summary
    """
    annual = compute_annual_means(temp_df)
    seasonal = compute_seasonal_means(temp_df)

    annual_trend = fit_trend(annual)
    djf_trend = fit_trend(seasonal["DJF"], value_col="seasonal_mean")
    jja_trend = fit_trend(seasonal["JJA"], value_col="seasonal_mean")

    return {
        "annual": {
            "data": annual.to_dict("records"),
            "trend": annual_trend,
        },
        "DJF": {
            "data": seasonal["DJF"].to_dict("records"),
            "trend": djf_trend,
        },
        "JJA": {
            "data": seasonal["JJA"].to_dict("records"),
            "trend": jja_trend,
        },
        "summary": {
            "warming_rate_c_per_decade": annual_trend["slope_per_decade"],
            "winter_warming_rate": djf_trend["slope_per_decade"],
            "summer_warming_rate": jja_trend["slope_per_decade"],
        },
    }


def analyze_precipitation(precip_df):
    """Precipitation trend analysis.

    Args:
        precip_df: DataFrame with columns 'date' and 'value' (mm)

    Returns:
        Dict with annual trend, seasonal trends
    """
    # Annual total precipitation
    df = precip_df.copy()
    df["year"] = df["date"].dt.year
    annual_total = df.groupby("year").agg(
        annual_mean=("value", "sum"),  # Using sum for total annual precip
        count=("value", "count"),
    ).reset_index()
    annual_total = annual_total[annual_total["count"] >= 330]

    annual_trend = fit_trend(annual_total)

    return {
        "annual": {
            "data": annual_total.to_dict("records"),
            "trend": annual_trend,
        },
        "summary": {
            "precip_trend_mm_per_decade": annual_trend["slope_per_decade"],
        },
    }


def cross_validate(glacier_change, snow_trend, temp_analysis):
    """Cross-validate satellite and ground-truth findings.

    Returns:
        Dict with consistency assessment
    """
    checks = []

    # Check 1: Temperature rising → glacier retreating
    temp_rising = temp_analysis["annual"]["trend"]["slope_per_decade"] > 0
    glacier_shrinking = glacier_change.get("percent_change", 0) < 0
    checks.append({
        "test": "Temperature rising correlates with glacier retreat",
        "temp_trend": temp_analysis["annual"]["trend"]["slope_per_decade"],
        "glacier_change_pct": glacier_change.get("percent_change", 0),
        "consistent": temp_rising == glacier_shrinking,
    })

    # Check 2: Temperature rising → snow days decreasing
    snow_decreasing = snow_trend["trend"]["slope_per_decade"] < 0
    checks.append({
        "test": "Temperature rising correlates with snow day reduction",
        "temp_trend": temp_analysis["annual"]["trend"]["slope_per_decade"],
        "snow_trend_days_per_decade": snow_trend["trend"]["slope_per_decade"],
        "consistent": temp_rising == snow_decreasing,
    })

    # Check 3: Snow days decreasing → glacier retreating
    checks.append({
        "test": "Snow day reduction correlates with glacier retreat",
        "snow_trend_days_per_decade": snow_trend["trend"]["slope_per_decade"],
        "glacier_change_pct": glacier_change.get("percent_change", 0),
        "consistent": snow_decreasing == glacier_shrinking,
    })

    all_consistent = all(c["consistent"] for c in checks)

    return {
        "checks": checks,
        "all_consistent": all_consistent,
        "summary": "All three independent data sources tell a coherent story."
        if all_consistent
        else "Some inconsistencies found — see individual checks for details.",
    }
