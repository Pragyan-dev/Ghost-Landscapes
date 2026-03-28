"""Compare claim assertions against measured data to produce verdicts."""


def assess_verdict(claim_with_evidence):
    """Produce a verdict for a claim based on mapped evidence.

    Args:
        claim_with_evidence: Dict with claim text, testability, and evidence

    Returns:
        Dict with verdict, confidence, and plain-language explanation
    """
    claim_text = claim_with_evidence["claim"].lower()
    evidence = claim_with_evidence.get("evidence", {})
    evidence_items = evidence.get("evidence_items", [])

    if not evidence_items:
        return {
            **claim_with_evidence,
            "verdict": "INSUFFICIENT_DATA",
            "verdict_confidence": "low",
            "explanation": "No evidence data available to test this claim.",
        }

    # Determine what the claim asserts
    asserts_stable_or_growing = any(
        kw in claim_text
        for kw in ["not retreat", "not shrink", "growing", "advancing", "stable",
                    "not melt", "increas", "not chang", "not warm", "not ris",
                    "no warm", "cool", "no change"]
    )

    asserts_declining = any(
        kw in claim_text
        for kw in ["retreat", "shrink", "melt", "declin", "disappear", "los",
                    "warm", "ris", "increas temperature", "heat"]
    )

    # Evaluate against evidence
    refutation_count = 0
    support_count = 0
    explanations = []

    for item in evidence_items:
        track = item.get("track")

        if track == "A":
            change_pct = item.get("change_pct", 0)
            if asserts_stable_or_growing and change_pct < -5:
                refutation_count += 1
                explanations.append(
                    f"Glacier area decreased by {abs(change_pct):.1f}% at {item['location']}, "
                    f"contradicting the claim of stability/growth."
                )
            elif asserts_declining and change_pct < -5:
                support_count += 1

        elif track == "B":
            slope = item.get("slope_per_decade", 0)
            p_value = item.get("p_value", 1)
            if asserts_stable_or_growing and slope < -2 and p_value < 0.05:
                refutation_count += 1
                explanations.append(
                    f"Snow cover at {item['location']} is declining by "
                    f"{abs(slope):.1f} days/decade (statistically significant)."
                )
            elif asserts_declining and slope < -2:
                support_count += 1

        elif track == "C":
            warming = item.get("warming_rate_c_per_decade", 0)
            p_value = item.get("p_value", 1)
            if asserts_stable_or_growing and warming > 0.1 and p_value < 0.05:
                refutation_count += 1
                explanations.append(
                    f"Temperature at {item['location']} is rising by "
                    f"{warming:.3f}°C/decade (statistically significant)."
                )
            elif asserts_declining and warming > 0.1:
                support_count += 1

    # Determine verdict
    if refutation_count > 0 and support_count == 0:
        verdict = "REFUTED"
        confidence = "high" if refutation_count >= 2 else "medium"
    elif support_count > 0 and refutation_count == 0:
        verdict = "SUPPORTED"
        confidence = "high" if support_count >= 2 else "medium"
    elif refutation_count > 0 and support_count > 0:
        verdict = "REFUTED" if refutation_count > support_count else "MIXED"
        confidence = "low"
    else:
        verdict = "INSUFFICIENT_DATA"
        confidence = "low"
        explanations.append("Evidence does not clearly support or refute this claim.")

    # Generate plain-language summary
    if verdict == "REFUTED":
        summary = (
            f"This claim is refuted by {refutation_count} independent line(s) of evidence. "
            + " ".join(explanations[:2])
        )
    elif verdict == "SUPPORTED":
        summary = f"This claim is supported by available evidence from {support_count} source(s)."
    else:
        summary = " ".join(explanations) if explanations else "Insufficient evidence for a definitive verdict."

    return {
        **claim_with_evidence,
        "verdict": verdict,
        "verdict_confidence": confidence,
        "explanation": summary,
        "refutation_count": refutation_count,
        "support_count": support_count,
    }


def assess_all_verdicts(mapped_claims):
    """Produce verdicts for all mapped claims.

    Returns:
        List of claims with verdicts
    """
    return [assess_verdict(claim) for claim in mapped_claims]
