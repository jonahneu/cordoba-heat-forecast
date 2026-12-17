"""Latest-forecast helpers for the dashboard (written by Claude Code at the student's request).

The recommended rule from the backtest (notebooks 03-06): damped persistence for 1-2 days ahead,
climatology + trend beyond that. Here it is applied to the most recent observed day.

Data flow, with fallbacks so the page never breaks:
  1. live fetch of the last ~2 weeks from the Open-Meteo archive (bias-corrected like the history);
  2. the last successful live fetch made in this session;
  3. the last successful live fetch saved on disk (data/processed/live_cache.csv, not tracked by git);
  4. the committed snapshot data/processed/latest_obs.csv (made by scripts/refresh_latest.py);
  5. the end of the ERA5 history in data/processed/era5_corrected_daily.csv.

The climatology and damping definitions are copied from notebook 03 (same harmonics, same rho).
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
HISTORY_PATH = PROC / "era5_corrected_daily.csv"
OFFSETS_PATH = PROC / "era5_bias_offsets.csv"
STATIONS_PATH = PROC / "stations.csv"
SNAPSHOT_PATH = PROC / "latest_obs.csv"      # committed: last successful refresh
LIVE_CACHE_PATH = PROC / "live_cache.csv"    # local only: last successful live fetch

API = "https://archive-api.open-meteo.com/v1/archive"
TZ = "America/Argentina/Cordoba"
N_HARMONICS = 3                # same as notebook 03
DAMPED_MAX_H = 2               # damped persistence for h <= 2, climatology + trend after
BACKTEST_H = [1, 2, 3, 5, 7, 14]
TARGET_VAR = {"tmax_c": "temperature_2m_max", "tmin_c": "temperature_2m_min"}

_LIVE_TTL_S = 3600             # reuse a successful fetch for an hour
_FAIL_RETRY_S = 300            # after a failure, do not retry for five minutes
_good: dict[str, tuple[float, pd.DataFrame]] = {}
_failed_at: dict[str, float] = {}


# ---------------------------------------------------------------- climatology + damped persistence
def design_matrix(dates, K: int = N_HARMONICS) -> np.ndarray:
    dates = pd.DatetimeIndex(dates)
    t = (dates - pd.Timestamp("2000-01-01")).days.values / 365.25
    doy = dates.day_of_year.values
    cols = [np.ones(len(dates)), t]
    for k in range(1, K + 1):
        w = 2 * np.pi * k * doy / 365.25
        cols += [np.sin(w), np.cos(w)]
    return np.column_stack(cols)


def fit_station(hist: pd.DataFrame, station: str, target: str) -> dict:
    """Fit climatology + trend on the whole history and the lag-1 Dec-Feb anomaly autocorrelation."""
    y = hist[hist["station"] == station].sort_values("date").set_index("date")[target]
    coefs, *_ = np.linalg.lstsq(design_matrix(y.index), y.values, rcond=None)
    anom = y - design_matrix(y.index) @ coefs
    djf = anom.index.month.isin([12, 1, 2])
    rho = float(anom[djf].corr(anom.shift(1)[djf]))
    return {"coefs": coefs, "rho": rho, "history_end": y.index.max()}


def forecast_table(fit: dict, obs: pd.DataFrame, target: str, n_days: int = 14) -> pd.DataFrame:
    """Forecast the n_days after the latest observation in obs (columns date, tmax_c, tmin_c)."""
    obs = obs.dropna(subset=[target]).sort_values("date")
    origin = pd.Timestamp(obs["date"].iloc[-1])
    y_origin = float(obs[target].iloc[-1])
    clim_origin = float((design_matrix([origin]) @ fit["coefs"])[0])
    anomaly = y_origin - clim_origin

    dates = pd.date_range(origin + pd.Timedelta(days=1), periods=n_days, freq="D")
    h = np.arange(1, n_days + 1)
    clim = design_matrix(dates) @ fit["coefs"]
    damped = clim + fit["rho"] ** h * anomaly
    use_damped = h <= DAMPED_MAX_H
    out = pd.DataFrame(
        {
            "date": dates,
            "h": h,
            "climatology": clim,
            "damped": damped,
            "forecast": np.where(use_damped, damped, clim),
            "method": np.where(use_damped, "Damped persistence", "Climatology + trend"),
        }
    )
    out.attrs.update(origin=origin, y_origin=y_origin, clim_origin=clim_origin, anomaly=anomaly, rho=fit["rho"])
    return out


def backtest_bands(results: pd.DataFrame, station: str, target: str, n_days: int = 14) -> pd.DataFrame:
    """10th/90th percentile of the backtest error (observed - forecast) for the rule used at each horizon.

    results is the long model_results frame with method labels already mapped (as in app.py).
    Horizons between backtested ones use the nearest shorter backtested horizon.
    """
    sub = results[(results["station"] == station) & (results["target"] == target)]
    rows = []
    for h in range(1, n_days + 1):
        hb = max(b for b in BACKTEST_H if b <= h)
        method = "Damped persistence" if h <= DAMPED_MAX_H else "Climatology + trend"
        r = sub[(sub["method"] == method) & (sub["h"] == hb)]
        resid = (r["y_true"] - r["y_pred"]).dropna()
        rows.append({"h": h, "lo": float(resid.quantile(0.10)), "hi": float(resid.quantile(0.90)), "n": len(resid)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- data access with fallbacks
def _today_local() -> pd.Timestamp:
    return pd.Timestamp.now(tz=TZ).tz_localize(None).normalize()


def fetch_recent(lat: float, lon: float, bias_tmax: float, bias_tmin: float, days: int = 14, timeout: float = 10) -> pd.DataFrame:
    """Last `days` complete days from the Open-Meteo archive, bias-corrected like the history.

    Raises on any failure or if nothing usable comes back.
    """
    today = _today_local()
    params = {
        "latitude": round(float(lat), 4),
        "longitude": round(float(lon), 4),
        "start_date": (today - pd.Timedelta(days=days)).date().isoformat(),
        "end_date": today.date().isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": TZ,
    }
    r = requests.get(API, params=params, timeout=timeout)
    r.raise_for_status()
    d = pd.DataFrame(r.json()["daily"])
    d["date"] = pd.to_datetime(d["time"])
    d = d[d["date"] < today].dropna(subset=["temperature_2m_max", "temperature_2m_min"])  # drop today (partial)
    if d.empty:
        raise ValueError("no complete recent days returned")
    return pd.DataFrame(
        {
            "date": d["date"].values,
            "tmax_c": d["temperature_2m_max"].values - bias_tmax,
            "tmin_c": d["temperature_2m_min"].values - bias_tmin,
        }
    )


def _read_obs_file(path: Path, station: str) -> pd.DataFrame | None:
    try:
        d = pd.read_csv(path, parse_dates=["date"])
    except Exception:
        return None
    d = d[d["station"] == station][["date", "tmax_c", "tmin_c"]].sort_values("date")
    return d if len(d) else None


def _save_live_cache(station: str, obs: pd.DataFrame) -> None:
    """Best effort: remember the last successful live fetch on disk (ignored if not writable)."""
    try:
        new = obs.assign(station=station)[["station", "date", "tmax_c", "tmin_c"]]
        if LIVE_CACHE_PATH.exists():
            old = pd.read_csv(LIVE_CACHE_PATH, parse_dates=["date"])
            new = pd.concat([old[old["station"] != station], new], ignore_index=True)
        new.to_csv(LIVE_CACHE_PATH, index=False)
    except Exception:
        pass


def get_observations(station: str, hist: pd.DataFrame, stations: pd.DataFrame, offsets: pd.DataFrame):
    """Return (obs, status). status has source, as_of (last observed date), and a message."""
    now = time.time()
    if station in _good and now - _good[station][0] < _LIVE_TTL_S:
        obs = _good[station][1]
        return obs, {"source": "live", "as_of": obs["date"].max(), "message": ""}

    error = ""
    if now - _failed_at.get(station, 0) > _FAIL_RETRY_S:
        try:
            s = stations.set_index("station").loc[station]
            o = offsets.set_index("station").loc[station]
            obs = fetch_recent(s["lat"], s["lon"], o["bias_tmax"], o["bias_tmin"])
            _good[station] = (now, obs)
            _save_live_cache(station, obs)
            return obs, {"source": "live", "as_of": obs["date"].max(), "message": ""}
        except Exception as e:  # network, HTTP, parsing: fall back below
            _failed_at[station] = now
            error = f"{type(e).__name__}: {e}"
    else:
        error = "recent fetch failed; not retrying for a few minutes"

    if station in _good:
        obs = _good[station][1]
        return obs, {"source": "session", "as_of": obs["date"].max(), "message": error}

    candidates = [(p, _read_obs_file(p, station)) for p in (LIVE_CACHE_PATH, SNAPSHOT_PATH)]
    candidates = [(p, d) for p, d in candidates if d is not None]
    if candidates:
        p, d = max(candidates, key=lambda pd_: pd_[1]["date"].max())
        src = "last live fetch saved on disk" if p == LIVE_CACHE_PATH else "saved snapshot"
        return d, {"source": src, "as_of": d["date"].max(), "message": error}

    d = hist[hist["station"] == station].sort_values("date")[["date", "tmax_c", "tmin_c"]].tail(14)
    return d, {"source": "ERA5 history", "as_of": d["date"].max(), "message": error}
