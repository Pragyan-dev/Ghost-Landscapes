"""Classify climate claims by testability with Earth observation data."""

import re
import yaml
from pathlib import Path


SATELLITE_PATTERNS = [
    r"glacier.*(not|aren't|isn't|no).*(retreat|shrink|melt|declin|reduc|disappear)",
    r"glacier.*(grow|advanc|expand|increas|stable|unchanged)",
    r"ice.*(not|aren't|isn't|no).*(melt|shrink|declin|retreat|los)",
    r"ice.*(grow|increas|expand|stable)",
    r"snow.*(not|aren't|isn't|no).*(declin|decreas|chang|reduc|less)",
    r"snow.*(increas|more|grow|stable|unchanged)",
    r"(no|not|isn't).*(glacier|ice).*(loss|retreat|shrink)",
    r"(arctic|alpine|mountain).*(ice|glacier).*(grow|stable|increas)",
]

STATION_PATTERNS = [
    r"(temperature|temp).*(not|isn't|aren't|no).*(ris|increas|warm|chang)",
    r"(no|not|isn't).*(warm|heat)",
    r"(cool|cold).*(trend|increas|more)",
    r"(temperature|temp).*(declin|decreas|drop|fall|cool)",
    r"(not|no).*(climate).*(chang|warm)",
]

UNTESTABLE_PATTERNS = [
    r"(policy|politic|econom|cost|tax|regulation|government)",
    r"(model|predict|forecast|project|scenario|simulation)",
    r"(media|conspir|hoax|fraud|scam)",
]


def classify_claim(claim_text):
    """Classify a single claim by testability.

    Args:
        claim_text: The claim text

    Returns:
        Tuple of (category, confidence, matched_pattern)
        category: 'TESTABLE_SATELLITE', 'TESTABLE_STATION', 'UNTESTABLE', 'AMBIGUOUS'
    """
    text = claim_text.lower()

    # Check satellite-testable patterns
    for pattern in SATELLITE_PATTERNS:
        if re.search(pattern, text):
            return "TESTABLE_SATELLITE", "high", pattern

    # Check station-testable patterns
    for pattern in STATION_PATTERNS:
        if re.search(pattern, text):
            return "TESTABLE_STATION", "high", pattern

    # Check untestable patterns
    for pattern in UNTESTABLE_PATTERNS:
        if re.search(pattern, text):
            return "UNTESTABLE", "high", pattern

    # Keyword-based fallback
    satellite_keywords = {"glacier", "ice", "snow", "frozen", "snowpack", "snowfall", "ice cap"}
    station_keywords = {"temperature", "warming", "heating", "degrees", "celsius"}

    words = set(text.split())
    if words & satellite_keywords:
        return "TESTABLE_SATELLITE", "low", "keyword_match"
    if words & station_keywords:
        return "TESTABLE_STATION", "low", "keyword_match"

    return "AMBIGUOUS", "low", "no_match"


def classify_all_claims(claims):
    """Classify a list of claims by testability.

    Args:
        claims: List of claim dicts with 'claim' key

    Returns:
        List of claim dicts with added 'testability' fields
    """
    classified = []
    for claim in claims:
        category, confidence, pattern = classify_claim(claim["claim"])
        classified.append({
            **claim,
            "testability_category": category,
            "testability_confidence": confidence,
            "matched_pattern": pattern,
        })
    return classified


def get_testability_summary(classified_claims):
    """Compute testability coverage statistics.

    Returns:
        Dict with counts and coverage rate
    """
    total = len(classified_claims)
    by_category = {}
    for claim in classified_claims:
        cat = claim["testability_category"]
        by_category[cat] = by_category.get(cat, 0) + 1

    testable = by_category.get("TESTABLE_SATELLITE", 0) + by_category.get("TESTABLE_STATION", 0)
    coverage_rate = testable / total if total > 0 else 0

    return {
        "total_claims": total,
        "by_category": by_category,
        "testable_count": testable,
        "testability_coverage_rate": round(coverage_rate, 3),
    }
