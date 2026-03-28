"""MOD10A1 snow cover data acquisition via NASA AppEEARS REST API."""

import json
import time
from pathlib import Path

import requests
import yaml
import pandas as pd


API_BASE = "https://appeears.earthdatacloud.nasa.gov/api"


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def get_token(username, password):
    """Authenticate with AppEEARS and get a bearer token.

    Raises a clear error if auth fails (common: AppEEARS app not authorized
    in Earthdata profile).
    """
    response = requests.post(
        f"{API_BASE}/login",
        auth=(username, password),
    )
    if response.status_code == 401:
        raise RuntimeError(
            "AppEEARS returned 401 Unauthorized.\n"
            "Your Earthdata username/password may be wrong, OR you need to approve "
            "the AppEEARS application in your Earthdata profile:\n"
            "  1. Go to https://urs.earthdata.nasa.gov/\n"
            "  2. Log in → Profile → Applications → Authorized Apps\n"
            "  3. Search for and approve 'AppEEARS'\n"
            "  4. Also approve 'NSIDC_DATAPOOL_OPS' while you're there\n"
            "  5. Re-run this notebook"
        )
    response.raise_for_status()
    return response.json()["token"]


def submit_point_task(token, location_id, latitude, longitude, start_date="01-01-2000", end_date="12-31-2025"):
    """Submit a point-based extraction task for MOD10A1 NDSI_Snow_Cover.

    Args:
        token: AppEEARS bearer token
        location_id: Location identifier
        latitude, longitude: Coordinates
        start_date, end_date: Date range in MM-DD-YYYY format

    Returns:
        Task ID string
    """
    task = {
        "task_type": "point",
        "task_name": f"ghost_landscapes_{location_id}",
        "params": {
            "dates": [{"startDate": start_date, "endDate": end_date}],
            "layers": [
                {
                    "product": "MOD10A1.061",
                    "layer": "NDSI_Snow_Cover",
                }
            ],
            "coordinates": [
                {
                    "id": location_id,
                    "longitude": longitude,
                    "latitude": latitude,
                }
            ],
        },
    }

    response = requests.post(
        f"{API_BASE}/task",
        json=task,
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    return response.json()["task_id"]


def check_task_status(token, task_id):
    """Check the status of an AppEEARS task."""
    response = requests.get(
        f"{API_BASE}/task/{task_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    return response.json()["status"]


def wait_for_task(token, task_id, poll_interval=30, max_wait=3600):
    """Poll until task completes or times out."""
    elapsed = 0
    while elapsed < max_wait:
        status = check_task_status(token, task_id)
        if status == "done":
            return True
        if status == "error":
            raise RuntimeError(f"AppEEARS task {task_id} failed")
        time.sleep(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"Task {task_id} did not complete within {max_wait}s")


def download_task_results(token, task_id, location_id, output_dir=None):
    """Download the CSV results of a completed task.

    Returns:
        Path to downloaded CSV file
    """
    if output_dir is None:
        output_dir = Path(__file__).parents[2] / "data" / "raw" / "mod10a1"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # List available files
    response = requests.get(
        f"{API_BASE}/bundle/{task_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    files = response.json()["files"]

    # Download CSV files
    output_path = None
    for f in files:
        if f["file_name"].endswith(".csv"):
            dl_response = requests.get(
                f"{API_BASE}/bundle/{task_id}/{f['file_id']}",
                headers={"Authorization": f"Bearer {token}"},
            )
            dl_response.raise_for_status()
            output_path = output_dir / f"{location_id}_mod10a1.csv"
            output_path.write_bytes(dl_response.content)

    return output_path


def submit_all_locations(username, password):
    """Submit AppEEARS tasks for all locations.

    Returns:
        Dict mapping location_id to task_id
    """
    config = load_config()
    token = get_token(username, password)
    task_ids = {}

    for loc_id, loc in config["locations"].items():
        task_id = submit_point_task(
            token, loc_id, loc["latitude"], loc["longitude"]
        )
        task_ids[loc_id] = task_id

    return task_ids


def load_snow_cover_data(location_id, data_dir=None):
    """Load downloaded MOD10A1 data as a pandas DataFrame.

    Returns:
        DataFrame with columns: date, ndsi_snow_cover
    """
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "raw" / "mod10a1"

    csv_path = Path(data_dir) / f"{location_id}_mod10a1.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"No MOD10A1 data found at {csv_path}")

    df = pd.read_csv(csv_path)
    # AppEEARS CSV format: Date column and MOD10A1.061 NDSI_Snow_Cover column
    df["date"] = pd.to_datetime(df["Date"])
    # Rename the NDSI column
    ndsi_cols = [c for c in df.columns if "NDSI" in c or "Snow" in c]
    if ndsi_cols:
        df = df.rename(columns={ndsi_cols[0]: "ndsi_snow_cover"})
    # Filter valid values (0-100, 237=inland water, 239=ocean, 250=cloud, 254=detector saturated, 255=fill)
    df = df[df["ndsi_snow_cover"].between(0, 100)]
    df = df[["date", "ndsi_snow_cover"]].sort_values("date").reset_index(drop=True)
    return df
