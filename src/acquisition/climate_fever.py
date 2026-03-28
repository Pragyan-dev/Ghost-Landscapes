"""climate_fever dataset acquisition and filtering from HuggingFace."""

import json
from pathlib import Path

from datasets import load_dataset
import yaml


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "claims_keywords.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def download_climate_fever():
    """Download the climate_fever dataset from HuggingFace.

    Returns:
        HuggingFace Dataset object
    """
    return load_dataset("climate_fever", split="test")


def filter_alpine_claims(dataset=None):
    """Filter climate_fever for Alpine/glacier/snow-related claims.

    Args:
        dataset: HuggingFace dataset, or None to download

    Returns:
        List of dicts with keys: claim_id, claim, evidences, claim_label
    """
    if dataset is None:
        dataset = download_climate_fever()

    config = load_config()
    all_keywords = (
        config["primary_keywords"]
        + config["secondary_keywords"]
        + config["location_keywords"]
        + config["german_keywords"]
    )
    all_keywords_lower = [k.lower() for k in all_keywords]

    filtered = []
    for i, row in enumerate(dataset):
        claim_lower = row["claim"].lower()
        matching_keywords = [k for k in all_keywords_lower if k in claim_lower]
        if matching_keywords:
            filtered.append({
                "claim_id": i,
                "claim": row["claim"],
                "evidences": row.get("evidences", []),
                "claim_label": row.get("claim_label", "UNKNOWN"),
                "matching_keywords": matching_keywords,
            })

    return filtered


def save_filtered_claims(claims, output_dir=None):
    """Save filtered claims to JSON."""
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "climate_fever"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "filtered_alpine_claims.json"
    with open(output_path, "w") as f:
        json.dump(claims, f, indent=2)

    return output_path


def load_filtered_claims(data_dir=None):
    """Load previously filtered claims from JSON.

    If the file doesn't exist, automatically downloads and filters claims.
    """
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "raw" / "climate_fever"

    claims_path = Path(data_dir) / "filtered_alpine_claims.json"
    if not claims_path.exists():
        print("Filtered claims not found — downloading and filtering climate_fever...")
        dataset = download_climate_fever()
        filtered = filter_alpine_claims(dataset)
        save_filtered_claims(filtered, data_dir)
        print(f"  Filtered {len(filtered)} claims from {len(dataset)} total.")

    with open(claims_path) as f:
        return json.load(f)
