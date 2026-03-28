"""ECA&D (European Climate Assessment & Dataset) station data acquisition."""

import time
import zipfile
from pathlib import Path

import pandas as pd
import requests
import yaml


# ECA&D blended data download URLs
ECAD_BASE_URL = "https://knmi-ecad-assets-prd.s3.amazonaws.com/download"
ECAD_URLS = {
    "TG": f"{ECAD_BASE_URL}/ECA_blend_tg.zip",  # Mean temperature (~870 MB)
    "RR": f"{ECAD_BASE_URL}/ECA_blend_rr.zip",  # Precipitation (~1.8 GB)
}

# Maximum download time per file (seconds)
MAX_DOWNLOAD_TIME = 600  # 10 minutes


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def download_ecad_variable(variable, output_dir=None):
    """Download ECA&D blended data for a variable (TG or RR).

    Args:
        variable: 'TG' (temperature) or 'RR' (precipitation)
        output_dir: Output directory

    Returns:
        Path to extracted directory
    """
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "ecad"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    var_dir = output_dir / variable.lower()
    if var_dir.exists() and list(var_dir.glob("*.txt")):
        return var_dir

    zip_path = output_dir / f"ECA_blend_{variable.lower()}.zip"

    if not zip_path.exists():
        url = ECAD_URLS[variable]
        print(f"Downloading ECA&D {variable} from {url}...")
        response = requests.get(url, stream=True, timeout=(30, 60))
        response.raise_for_status()
        total = int(response.headers.get("content-length", 0))
        if total > 0:
            print(f"  File size: {total / 1e6:.0f} MB")
        downloaded = 0
        start_time = time.time()
        with open(zip_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=131072):
                f.write(chunk)
                downloaded += len(chunk)
                elapsed = time.time() - start_time
                if elapsed > MAX_DOWNLOAD_TIME:
                    f.close()
                    zip_path.unlink()
                    speed_mbps = (downloaded / 1e6) / elapsed
                    raise RuntimeError(
                        f"ECA&D {variable} download too slow ({speed_mbps:.1f} MB/s). "
                        f"Got {downloaded / 1e6:.0f}/{total / 1e6:.0f} MB in {elapsed:.0f}s. "
                        f"Try downloading manually from {url}"
                    )
                # Progress every 50 MB
                if downloaded % (50 * 1024 * 1024) < 131072:
                    pct = (downloaded / total * 100) if total > 0 else 0
                    speed = (downloaded / 1e6) / max(elapsed, 0.1)
                    print(f"  {downloaded / 1e6:.0f} MB ({pct:.0f}%) — {speed:.1f} MB/s")
        # Verify download completed
        if total > 0 and downloaded < total:
            zip_path.unlink()
            raise RuntimeError(
                f"ECA&D {variable} download incomplete: got {downloaded}/{total} bytes"
            )
        elapsed = time.time() - start_time
        print(f"  Downloaded {downloaded / 1e6:.0f} MB in {elapsed:.0f}s")

    # Validate zip before extracting
    try:
        with zipfile.ZipFile(zip_path, "r") as z:
            z.testzip()  # Returns name of first bad file, or None
    except zipfile.BadZipFile:
        print(f"  Corrupted zip detected, deleting and retrying...")
        zip_path.unlink()
        raise RuntimeError(
            f"ECA&D {variable} download was corrupted. Deleted. Re-run to retry."
        )

    var_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(var_dir)

    return var_dir


def find_station(variable, station_name):
    """Find a station ID by name in the ECA&D station list.

    Args:
        variable: 'TG' or 'RR'
        station_name: Station name to search for (case-insensitive partial match)

    Returns:
        Dict with station info (staid, name, country, lat, lon, elevation)
    """
    ecad_dir = Path(__file__).parents[2] / "data" / "raw" / "ecad"
    var_dir = ecad_dir / variable.lower()
    # stations.txt may only exist in one variable dir (e.g., TG) — search all
    stations_file = list(var_dir.glob("stations.txt")) or list(var_dir.glob("*stations*.txt"))
    if not stations_file:
        for sibling in ecad_dir.iterdir():
            if sibling.is_dir():
                stations_file = list(sibling.glob("stations.txt")) or list(sibling.glob("*stations*.txt"))
                if stations_file:
                    break

    if not stations_file:
        raise FileNotFoundError(f"No stations file found in {var_dir}")

    # Read stations file (skip header lines starting with non-numeric)
    lines = stations_file[0].read_text().splitlines()
    # Find the CSV header line (starts with "STAID,")
    header_idx = None
    for i, line in enumerate(lines):
        if line.strip().startswith("STAID,"):
            header_idx = i
            break

    if header_idx is None:
        raise ValueError("Could not find header in stations file")

    # Parse as fixed-width or comma-separated
    data_lines = lines[header_idx + 1:]
    stations = []
    for line in data_lines:
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 6:
            stations.append({
                "staid": int(parts[0]),
                "name": parts[1],
                "country": parts[2],
                "latitude": parts[3],
                "longitude": parts[4],
                "elevation": parts[5],
            })

    # Search by name
    matches = [s for s in stations if station_name.lower() in s["name"].lower()]
    if not matches:
        raise ValueError(f"No station matching '{station_name}' found")

    return matches[0]


def load_station_data(variable, staid):
    """Load daily data for a specific station.

    Args:
        variable: 'TG' or 'RR'
        staid: Station ID (integer)

    Returns:
        DataFrame with columns: date, value, quality
    """
    var_dir = Path(__file__).parents[2] / "data" / "raw" / "ecad" / variable.lower()

    # Find the station data file
    staid_str = str(staid).zfill(6)
    pattern = f"*{variable.upper()}*STAID{staid_str}*"
    files = list(var_dir.glob(pattern))

    if not files:
        # Try alternate pattern
        files = list(var_dir.glob(f"**/*{staid_str}*.txt"))

    if not files:
        raise FileNotFoundError(f"No data file for station {staid} ({variable})")

    # Read the data file, skipping header
    lines = files[0].read_text().splitlines()
    data_start = None
    for i, line in enumerate(lines):
        if "STAID" in line and "DATE" in line.upper():
            data_start = i + 1
            break

    if data_start is None:
        # Try reading as CSV with comment lines
        data_start = 0
        for i, line in enumerate(lines):
            if line.strip() and line.strip()[0].isdigit():
                data_start = i
                break

    records = []
    for line in lines[data_start:]:
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 5:
            # Format: STAID, SOUID, DATE, VALUE, QUALITY
            records.append({
                "staid": int(parts[0]),
                "date": pd.to_datetime(parts[2], format="%Y%m%d"),
                "value": int(parts[3]),
                "quality": int(parts[4]),
            })
        elif len(parts) == 4:
            records.append({
                "staid": int(parts[0]),
                "date": pd.to_datetime(parts[1], format="%Y%m%d"),
                "value": int(parts[2]),
                "quality": int(parts[3]),
            })

    df = pd.DataFrame(records)

    # For TG: values are in 0.1°C, convert to °C
    if variable == "TG":
        df["value"] = df["value"] / 10.0
    # For RR: values are in 0.1mm, convert to mm
    elif variable == "RR":
        df["value"] = df["value"] / 10.0

    # Filter out missing values (-9999 -> -999.9 after conversion)
    df = df[df["value"] > -999].copy()

    return df[["date", "value", "quality"]]


def load_location_climate_data(location_id):
    """Load temperature and precipitation data for a location.

    Returns:
        Tuple of (temp_df, precip_df)
    """
    config = load_config()
    station_name = config["locations"][location_id]["ecad_station"]

    temp_station = find_station("TG", station_name)
    temp_df = load_station_data("TG", temp_station["staid"])

    precip_df = None
    try:
        precip_station = find_station("RR", station_name)
        precip_df = load_station_data("RR", precip_station["staid"])
    except (FileNotFoundError, ValueError):
        pass  # RR data not downloaded — precipitation analysis unavailable

    return temp_df, precip_df
