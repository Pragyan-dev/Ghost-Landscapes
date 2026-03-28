# Ghost Landscapes

Ghost Landscapes is a hackathon project for **SpaceHacks 2026** focused on the **AIB: Climate Change and the Alpine Information Battle** track.

The project combines satellite imagery, snow-cover records, glacier inventories, climate station data, and media/claim analysis to build an evidence-driven toolkit for checking climate narratives about the European Alps.

## Why This Project Exists

Climate change in mountain regions is often discussed through opinion, headlines, and misinformation instead of direct evidence. Ghost Landscapes was built to make that evidence visible and explorable.

The core idea is simple:

- show how Alpine glaciers and snow cover have changed
- cross-check that change with ground-station temperature records
- connect those observations to climate claims and media narratives
- turn the results into visuals, evidence packages, and a public-facing web demo

## What The Project Includes

Ghost Landscapes has three main evidence tracks:

1. **Track A: Glacier Extent**
   Uses Sentinel-2 imagery and RGI 7.0 baseline outlines to estimate glacier area change.

2. **Track B: Snow Persistence**
   Uses MOD10A1 daily snow cover to estimate how snow-covered days are changing over time.

3. **Track C: Ground Truth**
   Uses ECA&D station data to measure local warming trends and cross-check the satellite-based story.

On top of that, the project includes:

- a claim classification and verdict pipeline
- evidence cards and HTML evidence packages
- QGIS scripts for cartographic layouts
- a static interactive website for demo and presentation

## Data Sources

- **Sentinel-2 L2A** via Microsoft Planetary Computer and Google Earth Engine
- **MOD10A1.061** snow cover via NASA AppEEARS
- **RGI 7.0** glacier outlines
- **ECA&D** climate station data
- **climate_fever** claim dataset
- **GDELT DOC 2.0** media reach and tone analysis

## Project Structure

```text
.
├── config/                  # Location, threshold, and claim keyword config
├── notebooks/               # End-to-end hackathon workflow
├── src/
│   ├── acquisition/         # Data download and loading
│   ├── processing/          # NDSI, cloud masking, snow/climate analysis
│   ├── analysis/            # Claim mapping, verdicts, metrics
│   ├── visualization/       # Plots, ghost overlays, QGIS helpers
│   └── export/              # HTML evidence packages
├── qgis_projects/           # Ready-to-run PyQGIS scripts
├── web/                     # Static demo website
└── serve_web_demo.sh        # One-command local website demo
```

## Quick Start

### 1. Run the web demo locally

From the project root:

```bash
./serve_web_demo.sh
```

Then open:

```text
http://127.0.0.1:8000
```

### 2. Run the analysis workflow

The notebook sequence is the main orchestration path:

1. `00_full_pipeline.ipynb`
2. `01_data_acquisition.ipynb`
3. `02_preprocessing.ipynb`
4. `03_track_a_glacier.ipynb`
5. `04_track_b_snow.ipynb`
6. `05_track_c_ground_truth.ipynb`
7. `06_claim_testing.ipynb`
8. `07_evidence_packages.ipynb`

### 3. Python environment

Install the project dependencies with:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

For the full pipeline you may also need:

- Earthdata credentials for AppEEARS and RGI access
- Google Earth Engine authentication for GEE exports
- QGIS for the cartographic scripts

## Demo Website

The website in `web/` is the easiest way to show the project during judging. It includes:

- a ghost overlay slider
- location switching across Mer de Glace, Aletsch, and Zugspitze
- glacier, snow, and temperature charts
- claim verdict cards with media reach context

Current Vercel deployment:

- [web-plum-psi-64.vercel.app](https://web-plum-psi-64.vercel.app)

## QGIS Maps

Ready-to-run scripts are available in `qgis_projects/` for:

- loading location-specific layers into QGIS
- generating before/after print layouts
- exporting ghost-overlay compositions

Run them from the **QGIS Python Console** after opening QGIS Desktop.

## Outputs

Generated outputs can include:

- NDSI rasters
- glacier area time series
- snow persistence trend charts
- temperature trend charts
- evidence card PNGs
- HTML evidence packages
- static web assets for the demo site

## Notes on Repository Hygiene

This repository is set up to ignore large raw/generated data, presentation files, zip archives, local deployment metadata, and one-off helper scripts.

That means the repository can stay focused on the code, configuration, and demo website rather than bulky local artifacts.

## Hackathon Positioning

Ghost Landscapes is designed as a practical climate communication and verification tool:

- scientifically grounded enough to show measurable change
- visual enough for non-specialists to understand quickly
- structured enough to scale to more glaciers and future claim-monitoring workflows

In short: it turns Alpine climate evidence into something people can inspect, not just something they are asked to trust.
