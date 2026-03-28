"""Jinja2-based HTML evidence package generator."""

import base64
import json
from pathlib import Path

from jinja2 import Template


EVIDENCE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ghost Landscapes — {{ location_name }} Evidence Package</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Georgia', serif;
            background: #1a1a2e;
            color: #e0e0e0;
            line-height: 1.6;
        }
        .container { max-width: 900px; margin: 0 auto; padding: 2rem; }
        header {
            text-align: center;
            padding: 3rem 0;
            border-bottom: 2px solid #16213e;
        }
        header h1 { font-size: 2.2rem; color: #e8e8e8; margin-bottom: 0.5rem; }
        header .subtitle { font-size: 1rem; color: #a0a0a0; font-style: italic; }
        .section {
            margin: 2rem 0;
            padding: 1.5rem;
            background: #16213e;
            border-radius: 8px;
        }
        .section h2 {
            font-size: 1.4rem;
            color: #64b5f6;
            margin-bottom: 1rem;
            border-bottom: 1px solid #0f3460;
            padding-bottom: 0.5rem;
        }
        .claim-card {
            background: #0f3460;
            border-left: 4px solid #e94560;
            padding: 1rem 1.5rem;
            margin: 1rem 0;
            border-radius: 0 8px 8px 0;
        }
        .claim-text { font-style: italic; font-size: 1.1rem; color: #f0f0f0; }
        .verdict-badge {
            display: inline-block;
            padding: 0.3rem 1rem;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.9rem;
            margin-top: 0.5rem;
        }
        .verdict-REFUTED { background: #f44336; color: white; }
        .verdict-SUPPORTED { background: #4caf50; color: white; }
        .verdict-INSUFFICIENT_DATA { background: #9e9e9e; color: white; }
        .verdict-MIXED { background: #ff9800; color: white; }
        .ghost-container {
            text-align: center;
            margin: 1rem 0;
        }
        .ghost-container img {
            max-width: 100%;
            border-radius: 8px;
            border: 1px solid #0f3460;
        }
        .metrics-table {
            width: 100%;
            border-collapse: collapse;
            margin: 1rem 0;
        }
        .metrics-table th, .metrics-table td {
            padding: 0.6rem 1rem;
            text-align: left;
            border-bottom: 1px solid #0f3460;
        }
        .metrics-table th { color: #64b5f6; font-weight: 600; }
        .metrics-table td { color: #d0d0d0; }
        .gdelt-stats {
            display: flex;
            gap: 2rem;
            flex-wrap: wrap;
        }
        .gdelt-stat {
            flex: 1;
            min-width: 150px;
            text-align: center;
            padding: 1rem;
            background: #0f3460;
            border-radius: 8px;
        }
        .gdelt-stat .number { font-size: 2rem; font-weight: bold; color: #64b5f6; }
        .gdelt-stat .label { font-size: 0.8rem; color: #a0a0a0; }
        .explanation {
            padding: 1rem;
            background: #0a1628;
            border-radius: 6px;
            margin-top: 1rem;
            font-size: 1rem;
            line-height: 1.8;
        }
        footer {
            text-align: center;
            padding: 2rem;
            color: #666;
            font-size: 0.85rem;
            border-top: 1px solid #16213e;
            margin-top: 2rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Ghost Landscapes</h1>
            <div class="subtitle">Evidence Package — {{ location_name }}</div>
        </header>

        {% if ghost_overlay_b64 %}
        <div class="section">
            <h2>Ghost Overlay</h2>
            <div class="ghost-container">
                <img src="data:image/png;base64,{{ ghost_overlay_b64 }}" alt="Ghost overlay showing historical vs current glacier extent">
            </div>
            <p style="text-align: center; color: #a0a0a0; margin-top: 0.5rem;">
                Red outline: RGI baseline (~2000) | Blue fill: Current extent (Sentinel-2)
            </p>
        </div>
        {% endif %}

        <div class="section">
            <h2>Measurements</h2>
            <table class="metrics-table">
                <tr><th>Metric</th><th>Value</th><th>Uncertainty</th></tr>
                {% for m in measurements %}
                <tr>
                    <td>{{ m.metric }}</td>
                    <td>{{ m.value }}</td>
                    <td>{{ m.uncertainty }}</td>
                </tr>
                {% endfor %}
            </table>
        </div>

        {% for claim in claims %}
        <div class="section">
            <h2>Claim Test</h2>
            <div class="claim-card">
                <div class="claim-text">"{{ claim.claim }}"</div>
                <span class="verdict-badge verdict-{{ claim.verdict }}">{{ claim.verdict }}</span>
            </div>

            <div class="explanation">
                {{ claim.explanation }}
            </div>

            {% if claim.gdelt %}
            <h3 style="color: #64b5f6; margin-top: 1.5rem; margin-bottom: 0.5rem;">Media Reach (GDELT)</h3>
            <div class="gdelt-stats">
                <div class="gdelt-stat">
                    <div class="number">{{ claim.gdelt.article_count }}</div>
                    <div class="label">Articles Found</div>
                </div>
                <div class="gdelt-stat">
                    <div class="number">{{ '%+.1f'|format(claim.gdelt.avg_tone) }}</div>
                    <div class="label">Average Tone</div>
                </div>
            </div>
            {% endif %}
        </div>
        {% endfor %}

        <footer>
            <p>Generated by Ghost Landscapes — Alpine Climate Verification Toolkit</p>
            <p>Data sources: Sentinel-2 (Copernicus), MOD10A1 (NASA), RGI 7.0 (GLIMS), ECA&D, GDELT, climate_fever</p>
        </footer>
    </div>
</body>
</html>"""


def image_to_base64(image_path):
    """Convert an image file to base64 string."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def generate_evidence_html(location_name, measurements, claims,
                            ghost_overlay_path=None, output_path=None):
    """Generate an HTML evidence package.

    Args:
        location_name: Name of the location
        measurements: List of dicts with metric, value, uncertainty
        claims: List of verdicted claim dicts
        ghost_overlay_path: Optional path to ghost overlay PNG
        output_path: Output HTML path

    Returns:
        HTML string
    """
    template = Template(EVIDENCE_TEMPLATE)

    ghost_b64 = None
    if ghost_overlay_path and Path(ghost_overlay_path).exists():
        ghost_b64 = image_to_base64(ghost_overlay_path)

    html = template.render(
        location_name=location_name,
        ghost_overlay_b64=ghost_b64,
        measurements=measurements,
        claims=claims,
    )

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html)

    return html


def generate_all_evidence_packages(locations_data, output_dir=None):
    """Generate evidence packages for all locations.

    Args:
        locations_data: Dict mapping location_id to {name, measurements, claims, ghost_path}
        output_dir: Output directory

    Returns:
        List of output file paths
    """
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "processed" / "evidence"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = []
    for loc_id, data in locations_data.items():
        output_path = output_dir / f"evidence_{loc_id}.html"
        generate_evidence_html(
            location_name=data["name"],
            measurements=data.get("measurements", []),
            claims=data.get("claims", []),
            ghost_overlay_path=data.get("ghost_path"),
            output_path=output_path,
        )
        paths.append(output_path)

    return paths
