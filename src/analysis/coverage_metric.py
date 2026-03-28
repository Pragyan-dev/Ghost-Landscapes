"""Compute disinformation reduction metrics."""


def compute_testability_coverage(classified_claims):
    """Compute the testability coverage rate.

    Of N climate claims about the Alps, X% are directly refutable using EO data.

    Args:
        classified_claims: List of claims with testability_category

    Returns:
        Dict with coverage statistics
    """
    total = len(classified_claims)
    testable = sum(
        1 for c in classified_claims
        if c.get("testability_category", "").startswith("TESTABLE")
    )
    by_category = {}
    for c in classified_claims:
        cat = c.get("testability_category", "UNKNOWN")
        by_category[cat] = by_category.get(cat, 0) + 1

    return {
        "total_claims": total,
        "testable_claims": testable,
        "coverage_rate": round(testable / total, 3) if total > 0 else 0,
        "by_category": by_category,
    }


def compute_disinformation_reduction(verdicted_claims):
    """Compute the weighted disinformation reduction metric.

    The gap between "how widely this claim spread" (GDELT article count)
    and "how easily satellite data disproves it" (verdict) is the
    disinformation reduction opportunity.

    Metric = sum(article_reach × is_refuted) / sum(article_reach)

    Args:
        verdicted_claims: List of claims with verdicts and GDELT data

    Returns:
        Dict with disinformation reduction metrics
    """
    total_reach = 0
    refuted_reach = 0
    claim_details = []

    for claim in verdicted_claims:
        gdelt = claim.get("gdelt", {})
        article_count = gdelt.get("article_count", 0)
        verdict = claim.get("verdict", "INSUFFICIENT_DATA")

        total_reach += article_count
        if verdict == "REFUTED":
            refuted_reach += article_count

        claim_details.append({
            "claim": claim["claim"][:80],
            "verdict": verdict,
            "article_count": article_count,
            "avg_tone": gdelt.get("avg_tone", 0),
        })

    reduction_rate = refuted_reach / total_reach if total_reach > 0 else 0

    return {
        "total_media_reach": total_reach,
        "refuted_media_reach": refuted_reach,
        "disinformation_reduction_rate": round(reduction_rate, 3),
        "interpretation": (
            f"Of {total_reach} articles carrying testable Alpine climate claims, "
            f"{refuted_reach} ({reduction_rate:.1%}) carried narratives that are "
            f"directly refutable with Earth observation data."
        ),
        "claim_details": claim_details,
    }


def full_metric_report(classified_claims, verdicted_claims):
    """Generate the complete disinformation metric report.

    Returns:
        Dict combining coverage and reduction metrics
    """
    coverage = compute_testability_coverage(classified_claims)
    reduction = compute_disinformation_reduction(verdicted_claims)

    return {
        "testability_coverage": coverage,
        "disinformation_reduction": reduction,
        "headline": (
            f"{coverage['coverage_rate']:.0%} of Alpine climate claims are testable with EO data. "
            f"Of media articles carrying these claims, "
            f"{reduction['disinformation_reduction_rate']:.0%} are directly refutable."
        ),
    }
