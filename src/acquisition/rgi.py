"""RGI 7.0 glacier inventory data acquisition and filtering."""

import os
import zipfile
from pathlib import Path

import geopandas as gpd
import requests
from shapely.geometry import Point
import yaml


# Primary: NSIDC DAAC (requires Earthdata Login)
RGI_URL_NSIDC = "https://daacdata.apps.nsidc.org/pub/DATASETS/nsidc0770_rgi_v7/regional_files/RGI2000-v7.0-G/RGI2000-v7.0-G-11_central_europe.zip"

# Fallback: OGGM/Bremen mirror (no auth needed, maintained by Fabien Maussion)
RGI_URL_GLIMS = "https://cluster.klima.uni-bremen.de/~fmaussion/misc/rgi7_data/rgi70_official/RGI2000-v7.0-G-global/RGI2000-v7.0-G-11_central_europe.zip"


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def _download_with_earthdata(url, output_path, username, password):
    """Download from NSIDC using Earthdata Login (handles OAuth redirects).

    Earthdata Login uses URS OAuth — the first request returns a 302 to
    urs.earthdata.nasa.gov, which issues a token and redirects back.
    We need to let requests follow all redirects with credentials attached.
    """
    session = requests.Session()

    # Set up a .netrc-style auth handler that works with redirects
    # The key: set auth on the session so it persists across redirects
    session.auth = (username, password)

    # First, hit the Earthdata token endpoint to pre-authenticate
    # This avoids the redirect dance for the actual download
    token_url = "https://urs.earthdata.nasa.gov/api/users/find_or_create_token"
    try:
        token_resp = session.post(token_url, timeout=30)
        if token_resp.status_code == 200:
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            if access_token:
                session.headers.update({"Authorization": f"Bearer {access_token}"})
                session.auth = None  # Use token instead of basic auth
    except Exception:
        pass  # Fall through to basic auth with redirect following

    # Download with redirect following
    response = session.get(url, stream=True, allow_redirects=True, timeout=120)
    response.raise_for_status()

    # Verify we got binary data, not an HTML login page
    content_type = response.headers.get("Content-Type", "")
    if "text/html" in content_type:
        # Read a small chunk to check
        first_chunk = next(response.iter_content(1024))
        if b"<html" in first_chunk.lower() or b"<!doctype" in first_chunk.lower():
            raise ValueError(
                "Got HTML instead of zip. Earthdata auth failed.\n"
                "Fix: Go to https://urs.earthdata.nasa.gov/profile → Applications → "
                "Authorize 'NSIDC_DATAPOOL_OPS' and 'NSIDC DAAC Data Access'."
            )

    with open(output_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=65536):
            f.write(chunk)

    # Final check: is it actually a zip?
    if output_path.stat().st_size < 50000:
        # RGI Region 11 is several MB; if tiny, it's probably HTML
        output_path.unlink()
        raise ValueError(
            f"Downloaded file too small ({output_path.stat().st_size} bytes) — "
            "likely an auth redirect page, not the actual data."
        )


def _download_direct(url, output_path):
    """Simple direct download (no auth)."""
    print(f"  Downloading from {url}...")
    response = requests.get(url, stream=True, timeout=120)
    response.raise_for_status()
    with open(output_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=65536):
            f.write(chunk)


def download_rgi(output_dir=None):
    """Download RGI 7.0 Region 11 (Central Europe) shapefiles.

    Tries three strategies in order:
    1. NSIDC with Earthdata Login token auth
    2. GLIMS/Bremen mirror (no auth, usually available)
    3. Error with instructions for manual download

    Returns:
        Path to the downloaded/extracted directory
    """
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "rgi"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    zip_path = output_dir / "RGI2000-v7.0-G-11_central_europe.zip"

    # Check if already downloaded and extracted
    shp_files = list(output_dir.glob("**/*.shp"))
    if shp_files:
        print(f"RGI data already present: {shp_files[0].name}")
        return output_dir

    # Clean up any previous failed downloads
    if zip_path.exists():
        try:
            zipfile.ZipFile(zip_path, "r").close()
        except zipfile.BadZipFile:
            print(f"  Removing invalid previous download: {zip_path}")
            zip_path.unlink()

    if not zip_path.exists():
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).parents[2] / ".env", override=True)
        username = os.getenv("EARTHDATA_USERNAME")
        password = os.getenv("EARTHDATA_PASSWORD")

        downloaded = False

        # Strategy 1: NSIDC with Earthdata Login
        if username and password:
            print("Attempting NSIDC download with Earthdata Login...")
            try:
                _download_with_earthdata(RGI_URL_NSIDC, zip_path, username, password)
                downloaded = True
                print("  NSIDC download successful.")
            except Exception as e:
                print(f"  NSIDC download failed: {e}")
                if zip_path.exists():
                    zip_path.unlink()

        # Strategy 2: GLIMS/Bremen mirror (no auth)
        if not downloaded:
            print("Attempting GLIMS/Bremen mirror download (no auth required)...")
            try:
                _download_direct(RGI_URL_GLIMS, zip_path)
                downloaded = True
                print("  GLIMS mirror download successful.")
            except Exception as e:
                print(f"  GLIMS mirror failed: {e}")
                if zip_path.exists():
                    zip_path.unlink()

        if not downloaded:
            raise RuntimeError(
                "Could not download RGI data from any source.\n"
                "Manual download options:\n"
                "  1. https://www.glims.org/RGI/ → Download RGI 7.0 → Region 11\n"
                "  2. https://nsidc.org/data/nsidc-0770/versions/7 (requires Earthdata Login)\n"
                f"  Place the zip in: {zip_path}"
            )

    # Validate and extract
    try:
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(output_dir)
    except zipfile.BadZipFile:
        zip_path.unlink()
        raise RuntimeError(
            f"Downloaded file is not a valid zip. Deleted it.\n"
            "This usually means Earthdata auth returned an HTML redirect page.\n"
            "Please re-run — the fallback GLIMS mirror will be tried next."
        )

    # Verify extraction produced shapefiles
    shp_files = list(output_dir.glob("**/*.shp"))
    if not shp_files:
        raise RuntimeError(
            f"Zip extracted but no .shp files found in {output_dir}.\n"
            "The zip may have a nested directory structure — check manually."
        )

    print(f"RGI data extracted: {len(shp_files)} shapefile(s)")
    return output_dir


def load_rgi_region():
    """Load all RGI Region 11 glacier outlines as a GeoDataFrame."""
    rgi_dir = Path(__file__).parents[2] / "data" / "raw" / "rgi"
    shp_files = list(rgi_dir.glob("**/*.shp"))
    if not shp_files:
        raise FileNotFoundError("RGI shapefiles not found. Run download_rgi() first.")
    return gpd.read_file(shp_files[0])


def find_glaciers_near_location(location_id, search_radius_km=10):
    """Find RGI glaciers near a specified location using spatial query.

    Args:
        location_id: Key from locations.yaml
        search_radius_km: Search radius in kilometers

    Returns:
        GeoDataFrame of matching glaciers
    """
    config = load_config()
    loc = config["locations"][location_id]

    gdf = load_rgi_region()

    # Create search point and buffer (approximate: 1 degree ≈ 111 km)
    point = Point(loc["longitude"], loc["latitude"])
    search_radius_deg = search_radius_km / 111.0
    search_area = point.buffer(search_radius_deg)

    # Spatial filter
    matches = gdf[gdf.geometry.intersects(search_area)].copy()
    matches["distance_km"] = matches.geometry.centroid.distance(point) * 111.0
    matches = matches.sort_values("distance_km")

    return matches


def get_glacier_baseline(location_id, search_radius_km=10):
    """Get the primary glacier polygon for a location (closest/largest match).

    Returns:
        Tuple of (GeoDataFrame with single glacier, glacier name, area_km2)
    """
    glaciers = find_glaciers_near_location(location_id, search_radius_km)

    if glaciers.empty:
        raise ValueError(f"No RGI glaciers found near {location_id}")

    # For well-known glaciers, take the largest nearby; otherwise the closest
    primary = glaciers.iloc[0:1]  # Closest by default

    # If there's a significantly larger glacier nearby, prefer it
    if len(glaciers) > 1:
        largest = glaciers.loc[glaciers.geometry.area.idxmax()]
        if largest.geometry.area > primary.iloc[0].geometry.area * 2:
            primary = glaciers.loc[[largest.name]]

    name = primary.iloc[0].get("glac_name", location_id)
    area_km2 = primary.iloc[0].get("area_km2", primary.geometry.area.iloc[0] * 111**2)

    return primary, name, area_km2
