"""GDELT DOC 2.0 API queries for media reach analysis."""

import json
import time
from pathlib import Path
from urllib.parse import quote

import requests
import pandas as pd


GDELT_API_BASE = "https://api.gdeltproject.org/api/v2/doc/doc"
REQUEST_DELAY = 2  # seconds between requests


def query_gdelt(keywords, start_date=None, end_date=None, source_countries=None, mode="artlist", max_records=250, theme=None):
    """Query GDELT DOC 2.0 API.

    Args:
        keywords: List of keywords (ORed together)
        start_date: Start date string (YYYYMMDDHHMMSS format)
        end_date: End date string
        source_countries: List of country codes to filter (e.g., ['CH', 'FR', 'DE', 'AT', 'IT'])
        mode: 'artlist' for articles, 'timeline' for time series, 'tonechart' for tone
        max_records: Maximum number of records
        theme: GDELT theme filter (e.g., 'ENV' for environmental)

    Returns:
        JSON response from GDELT
    """
    query_parts = [f'"{k}"' for k in keywords]
    query = "(" + " OR ".join(query_parts) + ")"

    if source_countries:
        country_filter = " OR ".join([f"sourcecountry:{cc}" for cc in source_countries])
        query += f" ({country_filter})"

    if theme:
        query += f" {theme}"

    params = {
        "query": query,
        "mode": mode,
        "format": "json",
        "maxrecords": max_records,
    }

    if start_date:
        params["startdatetime"] = start_date
    if end_date:
        params["enddatetime"] = end_date

    try:
        response = requests.get(GDELT_API_BASE, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except (requests.exceptions.RequestException, json.JSONDecodeError):
        return {"articles": []}


def get_claim_media_reach(claim_text, alpine_countries=None):
    """Analyze the media reach of a specific claim or narrative.

    Args:
        claim_text: The claim text to search for
        alpine_countries: Country codes to filter (defaults to Alpine countries)

    Returns:
        Dict with article_count, source_countries, avg_tone, date_range
    """
    # Extract key terms from claim (take top 3 most distinctive words)
    stop_words = {"the", "a", "an", "is", "are", "was", "were", "has", "have",
                  "had", "be", "been", "being", "do", "does", "did", "will",
                  "would", "could", "should", "may", "might", "shall", "can",
                  "not", "no", "and", "or", "but", "if", "in", "on", "at",
                  "to", "for", "of", "with", "by", "from", "that", "this",
                  "it", "its", "they", "their", "than", "more", "very",
                  "about", "say", "says", "said", "also", "just", "even",
                  "like", "one", "new", "much", "two", "yet", "since",
                  "during", "every", "same", "some", "only", "such", "over",
                  "any", "because", "mean", "means", "between", "show",
                  "shows", "according", "again", "claim", "claims", "tell",
                  "us", "seem", "past", "aspects", "case", "group", "experts",
                  "reported", "rate", "amount", "data", "figures", "official"}

    words = claim_text.lower().split()
    key_terms = []
    for w in words:
        cleaned = w.strip(".,;:!?\"'()[]{}")
        if cleaned not in stop_words and len(cleaned) >= 3 and not cleaned.isdigit():
            key_terms.append(cleaned)
    # Deduplicate while preserving order
    seen = set()
    unique_terms = []
    for t in key_terms:
        if t not in seen:
            seen.add(t)
            unique_terms.append(t)
    key_terms = ["climate"] + unique_terms[:3]

    time.sleep(REQUEST_DELAY)

    # Query for articles — no country filter, English sources only
    result = query_gdelt(key_terms, source_countries=alpine_countries, theme="sourcelang:eng")

    articles = result.get("articles", [])

    # Compute metrics
    article_count = len(articles)
    source_countries_found = {}
    tones = []

    for article in articles:
        country = article.get("sourcecountry", "unknown")
        source_countries_found[country] = source_countries_found.get(country, 0) + 1
        tone = article.get("tone", 0)
        if isinstance(tone, (int, float)):
            tones.append(tone)

    avg_tone = sum(tones) / len(tones) if tones else 0

    return {
        "article_count": article_count,
        "source_countries": source_countries_found,
        "avg_tone": round(avg_tone, 2),
        "key_terms_used": key_terms,
        "sample_titles": [a.get("title", "") for a in articles[:5]],
    }


def analyze_all_claims(claims, output_dir=None):
    """Run GDELT analysis for a list of claims.

    Args:
        claims: List of claim dicts (with 'claim' key)
        output_dir: Output directory for results

    Returns:
        List of dicts with claim + GDELT metrics
    """
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "gdelt"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Cap at 30 claims to stay within rate limits (~60s at 2s/query)
    if len(claims) > 30:
        print(f"  Capping at 30 of {len(claims)} claims to respect GDELT rate limits.")
        claims = claims[:30]

    results = []
    for i, claim in enumerate(claims):
        print(f"  GDELT query {i + 1}/{len(claims)}: {claim['claim'][:60]}...")
        media = get_claim_media_reach(claim["claim"])
        results.append({**claim, "gdelt": media})

    # Save results
    output_path = output_dir / "claims_media_reach.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    return results
