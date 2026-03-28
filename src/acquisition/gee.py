"""Google Earth Engine data export — Sentinel-2 composites and MOD10A1 as GeoTIFFs.

GEE handles cloud masking, compositing, and reprojection server-side, then exports
clean GeoTIFFs to Google Drive or local download. These GeoTIFFs are the inputs
for both the Python analysis pipeline and the QGIS cartography layer.

Prerequisites:
    pip install earthengine-api
    earthengine authenticate
"""

import os
import time
from pathlib import Path

import ee
import yaml


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def initialize_gee(project=None):
    """Initialize the Earth Engine API.

    Args:
        project: Optional GCP project ID. If None, uses default credentials.
    """
    try:
        if project:
            ee.Initialize(project=project)
        else:
            ee.Initialize()
        print("GEE initialized successfully.")
    except ee.EEException:
        ee.Authenticate()
        ee.Initialize(project=project) if project else ee.Initialize()


def get_aoi(location_id):
    """Get an ee.Geometry for a location from config."""
    config = load_config()
    bbox = config["locations"][location_id]["bbox"]
    return ee.Geometry.Rectangle(bbox)


# ---------------------------------------------------------------------------
# Sentinel-2 composite export
# ---------------------------------------------------------------------------

def mask_s2_clouds(image):
    """Cloud mask a Sentinel-2 SR image using the SCL band.

    Masks cloud shadow (3), cloud medium (8), cloud high (9), cirrus (10).
    """
    scl = image.select("SCL")
    mask = (
        scl.neq(3)   # Cloud shadow
        .And(scl.neq(8))   # Cloud medium probability
        .And(scl.neq(9))   # Cloud high probability
        .And(scl.neq(10))  # Thin cirrus
    )
    return image.updateMask(mask)


def compute_ndsi_gee(image):
    """Add an NDSI band to a Sentinel-2 image.

    NDSI = (B03 - B11) / (B03 + B11)
    """
    ndsi = image.normalizedDifference(["B3", "B11"]).rename("NDSI")
    return image.addBands(ndsi)


def create_s2_composite(location_id, year, months=(7, 8, 9)):
    """Create a cloud-free Sentinel-2 summer composite for a given year.

    Args:
        location_id: Key from locations.yaml
        year: Target year
        months: Tuple of month numbers for the composite window

    Returns:
        ee.Image — median composite with NDSI band
    """
    aoi = get_aoi(location_id)
    start = f"{year}-{months[0]:02d}-01"
    end_month = months[-1]
    # Handle month end: use first day of next month
    if end_month == 12:
        end = f"{year + 1}-01-01"
    else:
        end = f"{year}-{end_month + 1:02d}-01"

    collection = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
        .map(mask_s2_clouds)
        .map(compute_ndsi_gee)
    )

    composite = collection.median().clip(aoi)

    # Add metadata
    composite = composite.set({
        "location_id": location_id,
        "year": year,
        "composite_months": f"{months[0]}-{months[-1]}",
        "n_images": collection.size().getInfo(),
    })

    return composite


def export_s2_composite_to_drive(location_id, year, folder="ghost_landscapes", scale=20):
    """Export a Sentinel-2 composite to Google Drive as GeoTIFF.

    Exports the true-color (B4, B3, B2), SWIR (B11, B12), and NDSI bands.

    Args:
        location_id: Location key
        year: Target year
        folder: Google Drive folder name
        scale: Export resolution in meters (20m matches B11/B12 native)

    Returns:
        ee.batch.Task object
    """
    aoi = get_aoi(location_id)
    composite = create_s2_composite(location_id, year)

    # Select bands for export: true color + SWIR + NDSI + SCL info
    export_image = composite.select(["B4", "B3", "B2", "B8", "B11", "B12", "NDSI"])

    task = ee.batch.Export.image.toDrive(
        image=export_image,
        description=f"s2_{location_id}_{year}",
        folder=folder,
        fileNamePrefix=f"s2_{location_id}_{year}",
        region=aoi,
        scale=scale,
        crs="EPSG:32632",  # UTM 32N — covers the central Alps
        maxPixels=1e9,
        fileFormat="GeoTIFF",
    )
    task.start()
    return task


def export_s2_composite_local(location_id, year, output_dir=None, scale=20):
    """Export a Sentinel-2 composite as a local GeoTIFF via getDownloadURL.

    For small AOIs (< ~10 km²) this avoids the Drive round-trip.

    Args:
        location_id: Location key
        year: Target year
        output_dir: Local output directory
        scale: Resolution in meters

    Returns:
        Path to downloaded GeoTIFF
    """
    import requests

    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "gee" / "sentinel2"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"s2_{location_id}_{year}.tif"
    if output_path.exists():
        print(f"  Already exists: {output_path}")
        return output_path

    aoi = get_aoi(location_id)
    composite = create_s2_composite(location_id, year)
    export_image = composite.select(["B4", "B3", "B2", "B8", "B11", "B12", "NDSI"])

    url = export_image.getDownloadURL({
        "region": aoi,
        "scale": scale,
        "crs": "EPSG:32632",
        "format": "GEO_TIFF",
    })

    print(f"  Downloading S2 composite for {location_id} {year}...")
    response = requests.get(url)
    response.raise_for_status()
    output_path.write_bytes(response.content)
    print(f"  Saved: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# MOD10A1 snow cover export
# ---------------------------------------------------------------------------

def create_annual_snow_days_image(location_id, hydro_year):
    """Create a raster of annual snow day count from MOD10A1 for a hydrological year.

    Hydrological year: Oct 1 of (hydro_year - 1) to Sep 30 of hydro_year.

    Args:
        location_id: Location key
        hydro_year: Hydrological year (e.g., 2020 = Oct 2019 - Sep 2020)

    Returns:
        ee.Image with a single 'snow_days' band
    """
    aoi = get_aoi(location_id)
    start = f"{hydro_year - 1}-10-01"
    end = f"{hydro_year}-09-30"

    collection = (
        ee.ImageCollection("MODIS/061/MOD10A1")
        .filterBounds(aoi)
        .filterDate(start, end)
        .select("NDSI_Snow_Cover")
    )

    def is_snow(image):
        """Binary: 1 if NDSI >= 40, 0 otherwise. Mask invalid values."""
        valid = image.gte(0).And(image.lte(100))
        snow = image.gte(40).And(valid)
        return snow.rename("snow").updateMask(valid)

    snow_binary = collection.map(is_snow)
    snow_days = snow_binary.sum().rename("snow_days").clip(aoi)

    snow_days = snow_days.set({
        "location_id": location_id,
        "hydro_year": hydro_year,
        "n_images": collection.size().getInfo(),
    })

    return snow_days


def export_snow_days_to_drive(location_id, hydro_year, folder="ghost_landscapes", scale=500):
    """Export annual snow day count raster to Google Drive."""
    aoi = get_aoi(location_id)
    snow_days = create_annual_snow_days_image(location_id, hydro_year)

    task = ee.batch.Export.image.toDrive(
        image=snow_days,
        description=f"snow_{location_id}_{hydro_year}",
        folder=folder,
        fileNamePrefix=f"snow_{location_id}_{hydro_year}",
        region=aoi,
        scale=scale,
        crs="EPSG:32632",
        maxPixels=1e9,
        fileFormat="GeoTIFF",
    )
    task.start()
    return task


def export_snow_days_local(location_id, hydro_year, output_dir=None, scale=500):
    """Export annual snow day count as local GeoTIFF."""
    import requests

    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "gee" / "mod10a1"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"snow_{location_id}_{hydro_year}.tif"
    if output_path.exists():
        print(f"  Already exists: {output_path}")
        return output_path

    aoi = get_aoi(location_id)
    snow_days = create_annual_snow_days_image(location_id, hydro_year)

    url = snow_days.getDownloadURL({
        "region": aoi,
        "scale": scale,
        "crs": "EPSG:32632",
        "format": "GEO_TIFF",
    })

    print(f"  Downloading snow days for {location_id} HY{hydro_year}...")
    response = requests.get(url)
    response.raise_for_status()
    output_path.write_bytes(response.content)
    print(f"  Saved: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# NDSI difference map (baseline vs. current)
# ---------------------------------------------------------------------------

def create_ndsi_change_image(location_id, baseline_year=2016, current_year=2024):
    """Create an NDSI change image (current - baseline) for glacier retreat visualization.

    Returns:
        ee.Image with bands: NDSI_baseline, NDSI_current, NDSI_change
    """
    baseline = create_s2_composite(location_id, baseline_year).select("NDSI").rename("NDSI_baseline")
    current = create_s2_composite(location_id, current_year).select("NDSI").rename("NDSI_current")
    change = current.subtract(baseline).rename("NDSI_change")

    return baseline.addBands(current).addBands(change)


def export_ndsi_change_local(location_id, baseline_year=2016, current_year=2024, output_dir=None):
    """Export NDSI change map as local GeoTIFF for QGIS."""
    import requests

    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "gee" / "ndsi_change"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"ndsi_change_{location_id}_{baseline_year}_{current_year}.tif"
    if output_path.exists():
        return output_path

    aoi = get_aoi(location_id)
    change_image = create_ndsi_change_image(location_id, baseline_year, current_year)

    url = change_image.getDownloadURL({
        "region": aoi,
        "scale": 20,
        "crs": "EPSG:32632",
        "format": "GEO_TIFF",
    })

    print(f"  Downloading NDSI change for {location_id} ({baseline_year} vs {current_year})...")
    response = requests.get(url)
    response.raise_for_status()
    output_path.write_bytes(response.content)
    return output_path


# ---------------------------------------------------------------------------
# Batch export all locations
# ---------------------------------------------------------------------------

def export_all_locations(mode="local", years=None, snow_years=None):
    """Export Sentinel-2 composites and MOD10A1 snow day rasters for all locations.

    Args:
        mode: 'local' for direct download, 'drive' for Google Drive export
        years: List of years for S2 composites (default: [2016, 2018, 2020, 2022, 2024])
        snow_years: List of hydro years for snow (default: [2001, 2005, 2010, 2015, 2020, 2025])

    Returns:
        Dict with export metadata
    """
    config = load_config()
    if years is None:
        years = [2016, 2018, 2020, 2022, 2024]
    if snow_years is None:
        snow_years = [2001, 2005, 2010, 2015, 2020, 2025]

    export_fn_s2 = export_s2_composite_local if mode == "local" else export_s2_composite_to_drive
    export_fn_snow = export_snow_days_local if mode == "local" else export_snow_days_to_drive

    metadata = {}
    for loc_id in config["locations"]:
        print(f"\n{'='*60}")
        print(f"Exporting data for {loc_id}")

        loc_meta = {"s2_composites": [], "snow_rasters": []}

        # Sentinel-2 composites
        for year in years:
            try:
                result = export_fn_s2(loc_id, year)
                loc_meta["s2_composites"].append({"year": year, "status": "ok", "path": str(result)})
            except Exception as e:
                loc_meta["s2_composites"].append({"year": year, "status": f"error: {e}"})
                print(f"  Error S2 {year}: {e}")

        # MOD10A1 snow day rasters
        for hy in snow_years:
            try:
                result = export_fn_snow(loc_id, hy)
                loc_meta["snow_rasters"].append({"hydro_year": hy, "status": "ok", "path": str(result)})
            except Exception as e:
                loc_meta["snow_rasters"].append({"hydro_year": hy, "status": f"error: {e}"})
                print(f"  Error snow HY{hy}: {e}")

        # NDSI change map
        try:
            result = export_ndsi_change_local(loc_id)
            loc_meta["ndsi_change"] = str(result)
        except Exception as e:
            loc_meta["ndsi_change"] = f"error: {e}"

        metadata[loc_id] = loc_meta

    return metadata


def wait_for_drive_tasks(tasks, poll_interval=30):
    """Wait for a list of GEE Drive export tasks to complete.

    Args:
        tasks: List of ee.batch.Task objects
        poll_interval: Seconds between status checks
    """
    pending = list(tasks)
    while pending:
        still_pending = []
        for task in pending:
            status = task.status()
            state = status["state"]
            desc = status.get("description", "unknown")
            if state in ("COMPLETED", "FAILED", "CANCELLED"):
                print(f"  {desc}: {state}")
            else:
                still_pending.append(task)
        pending = still_pending
        if pending:
            print(f"  {len(pending)} tasks still running...")
            time.sleep(poll_interval)
