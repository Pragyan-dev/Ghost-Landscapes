"""Map testable claims to specific analysis track outputs."""


def map_claim_to_evidence(claim, glacier_results, snow_results, climate_results):
    """Map a classified claim to the relevant analysis evidence.

    Args:
        claim: Classified claim dict (with testability_category)
        glacier_results: Dict of location_id -> glacier change data (Track A)
        snow_results: Dict of location_id -> snow persistence data (Track B)
        climate_results: Dict of location_id -> climate trend data (Track C)

    Returns:
        Dict with claim + mapped evidence from relevant tracks
    """
    category = claim.get("testability_category", "AMBIGUOUS")
    evidence = {"tracks_used": [], "evidence_items": []}

    if category == "TESTABLE_SATELLITE":
        # Map to Track A (glacier) and Track B (snow)
        claim_lower = claim["claim"].lower()

        # Glacier-related claims → Track A
        if any(kw in claim_lower for kw in ["glacier", "ice"]):
            evidence["tracks_used"].append("A")
            for loc_id, data in glacier_results.items():
                evidence["evidence_items"].append({
                    "track": "A",
                    "location": loc_id,
                    "metric": "glacier_area_change",
                    "baseline_km2": data.get("baseline_area_km2"),
                    "change_km2": data.get("absolute_change_km2"),
                    "change_pct": data.get("percent_change"),
                    "description": (
                        f"{data.get('location_id', loc_id)}: "
                        f"{data.get('absolute_change_km2', 0):+.3f} km² "
                        f"({data.get('percent_change', 0):+.1f}%) since RGI baseline (~2000)"
                    ),
                })

        # Snow-related claims → Track B
        if any(kw in claim_lower for kw in ["snow", "snowfall", "snowpack"]):
            evidence["tracks_used"].append("B")
            for loc_id, data in snow_results.items():
                trend = data.get("trend", {})
                evidence["evidence_items"].append({
                    "track": "B",
                    "location": loc_id,
                    "metric": "snow_days_trend",
                    "slope_per_decade": trend.get("slope_per_decade"),
                    "r_squared": trend.get("r_squared"),
                    "p_value": trend.get("p_value"),
                    "description": (
                        f"{loc_id}: {trend.get('slope_per_decade', 0):+.1f} snow days/decade "
                        f"(R²={trend.get('r_squared', 0):.3f}, p={trend.get('p_value', 1):.2e})"
                    ),
                })

        # If neither matched specifically, include both
        if not evidence["tracks_used"]:
            evidence["tracks_used"] = ["A", "B"]

    elif category == "TESTABLE_STATION":
        # Map to Track C (ground-truth)
        evidence["tracks_used"].append("C")
        for loc_id, data in climate_results.items():
            annual = data.get("annual", {}).get("trend", {})
            evidence["evidence_items"].append({
                "track": "C",
                "location": loc_id,
                "metric": "temperature_trend",
                "warming_rate_c_per_decade": annual.get("slope_per_decade"),
                "r_squared": annual.get("r_squared"),
                "p_value": annual.get("p_value"),
                "description": (
                    f"{loc_id}: {annual.get('slope_per_decade', 0):+.3f} °C/decade "
                    f"(R²={annual.get('r_squared', 0):.3f}, p={annual.get('p_value', 1):.2e})"
                ),
            })

    return {**claim, "evidence": evidence}


def map_all_claims(claims, glacier_results, snow_results, climate_results):
    """Map all testable claims to evidence.

    Args:
        claims: List of classified claim dicts
        glacier_results: Dict of location_id -> glacier change data
        snow_results: Dict of location_id -> snow persistence data
        climate_results: Dict of location_id -> climate trend data

    Returns:
        List of claims with mapped evidence (only testable claims)
    """
    mapped = []
    for claim in claims:
        if claim.get("testability_category", "").startswith("TESTABLE"):
            mapped.append(
                map_claim_to_evidence(claim, glacier_results, snow_results, climate_results)
            )
    return mapped
