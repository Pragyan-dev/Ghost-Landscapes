"""Matplotlib-based evidence card renderer for claim verdicts."""

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


VERDICT_COLORS = {
    "REFUTED": "#F44336",
    "SUPPORTED": "#4CAF50",
    "INSUFFICIENT_DATA": "#9E9E9E",
    "MIXED": "#FF9800",
}


def create_evidence_card(claim_data, output_path=None, figsize=(10, 6)):
    """Create a visual evidence card for a single claim verdict.

    Args:
        claim_data: Dict with claim, verdict, explanation, evidence, gdelt
        output_path: Optional output path for PNG
        figsize: Figure size tuple

    Returns:
        matplotlib Figure
    """
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.set_axis_off()

    verdict = claim_data.get("verdict", "INSUFFICIENT_DATA")
    color = VERDICT_COLORS.get(verdict, "#9E9E9E")

    # Background
    bg = mpatches.FancyBboxPatch((0.1, 0.1), 9.8, 5.8, boxstyle="round,pad=0.2",
                                  facecolor="white", edgecolor=color, linewidth=3)
    ax.add_patch(bg)

    # Verdict badge
    badge = mpatches.FancyBboxPatch((7.5, 4.8), 2.2, 0.8, boxstyle="round,pad=0.15",
                                     facecolor=color, edgecolor="none")
    ax.add_patch(badge)
    ax.text(8.6, 5.2, verdict, fontsize=12, fontweight="bold", color="white",
            ha="center", va="center")

    # Claim text
    claim_text = claim_data.get("claim", "No claim text")
    if len(claim_text) > 100:
        claim_text = claim_text[:97] + "..."
    ax.text(0.5, 5.2, f'"{claim_text}"', fontsize=11, fontstyle="italic",
            wrap=True, ha="left", va="center",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f5f5f5", edgecolor="none"))

    # Evidence summary
    explanation = claim_data.get("explanation", "")
    if len(explanation) > 200:
        explanation = explanation[:197] + "..."
    ax.text(0.5, 3.8, "Evidence:", fontsize=10, fontweight="bold")
    ax.text(0.5, 3.3, explanation, fontsize=9, wrap=True, va="top",
            color="#333333")

    # GDELT media reach
    gdelt = claim_data.get("gdelt", {})
    article_count = gdelt.get("article_count", 0)
    avg_tone = gdelt.get("avg_tone", 0)
    ax.text(0.5, 1.5, "Media Reach:", fontsize=10, fontweight="bold")
    ax.text(0.5, 1.0, f"{article_count} articles  |  Avg tone: {avg_tone:+.1f}",
            fontsize=9, color="#666666")

    # Tracks used
    tracks = claim_data.get("evidence", {}).get("tracks_used", [])
    track_labels = {"A": "Glacier Extent", "B": "Snow Persistence", "C": "Climate Station"}
    tracks_text = ", ".join([f"Track {t} ({track_labels.get(t, t)})" for t in tracks])
    ax.text(0.5, 0.5, f"Data sources: {tracks_text}", fontsize=8, color="#999999")

    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="white")

    return fig


def create_verdict_summary_chart(verdicted_claims, output_path=None):
    """Create a summary chart showing verdict distribution.

    Returns:
        matplotlib Figure
    """
    verdicts = [c.get("verdict", "UNKNOWN") for c in verdicted_claims]
    counts = {}
    for v in verdicts:
        counts[v] = counts.get(v, 0) + 1

    labels = list(counts.keys())
    values = list(counts.values())
    colors = [VERDICT_COLORS.get(l, "#9E9E9E") for l in labels]

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.barh(labels, values, color=colors, edgecolor="white", linewidth=1.5)

    for bar, val in zip(bars, values):
        ax.text(bar.get_width() + 0.2, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontweight="bold")

    ax.set_xlabel("Number of Claims")
    ax.set_title("Claim Verdict Distribution", fontweight="bold")
    ax.invert_yaxis()
    plt.tight_layout()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=150, bbox_inches="tight")

    return fig
