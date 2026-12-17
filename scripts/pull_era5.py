"""Pull daily TMAX/TMIN history (ERA5 via Open-Meteo) at the 9 SMN Cordoba stations.

Outputs
- data/processed/stations.csv            station metadata (decimal-degree coords, SMN elevation)
- data/raw/openmeteo/era5_daily.csv      long format: station, date, tmax, tmin
- data/raw/openmeteo/era5_grid_meta.csv  ERA5 grid elevation returned per station (for the bias check)

Run from the repo root:  .venv/Scripts/python.exe scripts/pull_era5.py
Written with Claude Code assistance (data pull only); cite in the AI-use note.
"""
import re
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
SMN_STATIONS = ROOT / "data/raw/smn/estaciones_smn.txt"
OUT_STATIONS = ROOT / "data/processed/stations.csv"
OUT_DIR = ROOT / "data/raw/openmeteo"

START = "1991-01-01"  # 35+ years; ERA5 itself goes back to 1940
END = (date.today() - timedelta(days=7)).isoformat()  # archive lags a few days
API = "https://archive-api.open-meteo.com/v1/archive"


def load_cordoba_stations() -> pd.DataFrame:
    """Parse the fixed-width SMN station list, keep PROVINCIA == CORDOBA."""
    rows = []
    with open(SMN_STATIONS, encoding="latin-1") as f:
        for line in f:
            m = re.match(
                r"^(?P<name>.{31})(?P<prov>.{37})\s*"
                r"(?P<lat_d>-?\d+)\s+(?P<lat_m>\d+)\s+"
                r"(?P<lon_d>-?\d+)\s+(?P<lon_m>\d+)\s+"
                r"(?P<alt>-?\d+)\s+(?P<nro>\d+)\s*(?P<oaci>\S*)",
                line,
            )
            if not m:
                continue
            g = m.groupdict()
            if g["prov"].strip() != "CORDOBA":
                continue
            lat_d, lon_d = int(g["lat_d"]), int(g["lon_d"])
            rows.append(
                {
                    "station": g["name"].strip(),
                    "smn_id": int(g["nro"]),
                    "oaci": g["oaci"],
                    "lat": lat_d - int(g["lat_m"]) / 60 if lat_d < 0 else lat_d + int(g["lat_m"]) / 60,
                    "lon": lon_d - int(g["lon_m"]) / 60 if lon_d < 0 else lon_d + int(g["lon_m"]) / 60,
                    "smn_elev_m": int(g["alt"]),
                }
            )
    return pd.DataFrame(rows)


def fetch(lat: float, lon: float, retries: int = 5) -> dict:
    params = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "start_date": START,
        "end_date": END,
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": "America/Argentina/Cordoba",
        "models": "era5",
    }
    for attempt in range(retries):
        r = requests.get(API, params=params, timeout=120)
        if r.status_code == 200:
            return r.json()
        wait = 30 * (attempt + 1)
        print(f"  HTTP {r.status_code}: {r.text[:120]!r}; retrying in {wait}s")
        time.sleep(wait)
    r.raise_for_status()


def main() -> None:
    OUT_STATIONS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    stations = load_cordoba_stations()
    assert len(stations) == 9, f"expected 9 Cordoba stations, got {len(stations)}"
    stations.to_csv(OUT_STATIONS, index=False)
    print(stations.to_string(index=False))

    frames, meta = [], []
    for s in stations.itertuples():
        print(f"Fetching {s.station} ({s.lat:.3f}, {s.lon:.3f}) {START}..{END}")
        js = fetch(s.lat, s.lon)
        d = js["daily"]
        frames.append(
            pd.DataFrame(
                {
                    "station": s.station,
                    "date": pd.to_datetime(d["time"]),
                    "tmax": d["temperature_2m_max"],
                    "tmin": d["temperature_2m_min"],
                }
            )
        )
        meta.append(
            {
                "station": s.station,
                "era5_lat": js["latitude"],
                "era5_lon": js["longitude"],
                "era5_elev_m": js["elevation"],
                "smn_elev_m": s.smn_elev_m,
            }
        )
        time.sleep(5)  # be polite to the free API

    daily = pd.concat(frames, ignore_index=True)
    daily.to_csv(OUT_DIR / "era5_daily.csv", index=False)
    pd.DataFrame(meta).to_csv(OUT_DIR / "era5_grid_meta.csv", index=False)

    print(f"\nSaved {len(daily):,} rows. Missing tmax/tmin: {daily.tmax.isna().sum()}/{daily.tmin.isna().sum()}")
    print(pd.DataFrame(meta).to_string(index=False))


if __name__ == "__main__":
    main()
