"""Refresh the committed fallback snapshot data/processed/latest_obs.csv (written by Claude Code).

Pulls the last ~2 weeks of daily TMAX/TMIN for the 9 stations from the Open-Meteo archive,
bias-corrects them with data/processed/era5_bias_offsets.csv, and saves them. The dashboard
falls back to this file when its own live fetch fails.

Run from the repo root:  .venv/Scripts/python.exe scripts/refresh_latest.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import live_forecast as lf  # noqa: E402


def main() -> None:
    stations = pd.read_csv(lf.STATIONS_PATH)
    offsets = pd.read_csv(lf.OFFSETS_PATH).set_index("station")
    frames = []
    for _, s in stations.iterrows():
        o = offsets.loc[s["station"]]
        obs = lf.fetch_recent(s["lat"], s["lon"], o["bias_tmax"], o["bias_tmin"], days=21)
        print(f"{s['station']}: {obs['date'].min().date()} .. {obs['date'].max().date()} ({len(obs)} days)")
        frames.append(obs.assign(station=s["station"]))
    out = pd.concat(frames, ignore_index=True)[["station", "date", "tmax_c", "tmin_c"]]
    out.to_csv(lf.SNAPSHOT_PATH, index=False)
    print(f"saved {len(out)} rows to {lf.SNAPSHOT_PATH}")


if __name__ == "__main__":
    main()
