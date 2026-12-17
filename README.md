# Cordoba heat forecast

CSCI E-116 (Dynamic Modeling and Forecasting in Big Data) final project, Jonah Neugeboren, December 2026.

**Live dashboard:** https://cordoba-heat-forecast.streamlit.app/ The free host puts apps to sleep after a period of
inactivity: if you see a "wake this app up" page, click the button and wait about 30 seconds.

## What this project is

Daily maximum and minimum temperature (TMAX, TMIN) at the 9 SMN weather stations in Cordoba province, Argentina,
and the question of how many days ahead a statistical forecast beats a plain seasonal average with a warming trend
("climatology + trend").

- **Data:** 1991 to 2026 daily temperatures from the ERA5 reanalysis, bias-corrected against one year of SMN station readings.
- **Validation:** rolling-origin, expanding window. Models are trained through Nov 30 of each year and forecast
  every day of the following Dec-Feb summer, for four test summers (2022-23 to 2025-26), at horizons of
  1, 2, 3, 5, 7 and 14 days. Skill is `1 - MSE(model) / MSE(climatology + trend)`.
- **Methods compared:** climatology + trend, persistence, damped persistence, ARIMA, Prophet, a dynamic factor model,
  and Chronos-Bolt (a pretrained time-series foundation model, used zero-shot).
- **Dashboard:** a Streamlit app with a latest-forecast page, the backtest results, a forecast explorer, and methods.

The project extends my CSCI E-108 project on informal-settlement vulnerability (Neugeboren, 2026, linked below); it
does not reuse that project's analysis.

## The dashboard

| Page | What it shows |
|---|---|
| Overview | Motivation, headline skill numbers for the chosen station, and the findings |
| Latest forecast | The recommended rule (damped persistence for days 1-2, climatology + trend after) applied to the most recent observed day, with 80% ranges from the backtest |
| Skill vs horizon | Skill (or RMSE / MAE) of every method by horizon, and the spread across the four test summers |
| Forecast explorer | Backtest forecasts against what happened, for one summer and one horizon |
| Methods & validation | Data, validation design, methods, limitations |
| About | How to use the dashboard, references, and the AI tools used |

## Repository layout

```
app/            Streamlit dashboard (app.py), its text (content.py), and the latest-forecast code (live_forecast.py)
notebooks/      01 bias check -> 02 EDA -> 03 baselines and harness -> 04 ARIMA and Prophet -> 05 DFM -> 06 Chronos
scripts/        pull_era5.py (ERA5 history), refresh_latest.py (fallback snapshot for the latest-forecast page)
data/raw/       SMN station list and temperatures, ERA5 pull from Open-Meteo
data/processed/ bias offsets, corrected daily series, backtest results (model_results.csv), latest snapshot
AI_USE_LOG.md   dated log of how Claude Code was used (see "AI tools" below)
```

The notebooks are numbered in the order they were run. Each one reads files from the earlier ones and writes the
files in `data/processed/`:

| Notebook | Purpose | Writes |
|---|---|---|
| 01_bias_check | ERA5 versus SMN station readings; per-station bias | `era5_bias_offsets.csv` |
| 02_eda | Corrected series, seasonality, trend, stationarity, station correlation, heat threshold | `era5_corrected_daily.csv` |
| 03_baselines | Rolling-origin harness; climatology + trend, persistence, damped persistence | `baseline_results.csv` |
| 04_arima_prophet | ARIMA and Prophet through the same harness | `model_results.csv` |
| 05_dfm | Dynamic factor model across the 9 stations | `model_results.csv` (appends) |
| 06_chronos | Chronos-Bolt zero-shot forecasts, scored with MAE, RMSE and MAPE | `model_results.csv` (appends) |

## Data

- **Servicio Meteorologico Nacional (SMN), Argentina.** Station list and 365-day temperature record (open data via
  datos.gob.ar), retrieved July 2026. Used for the bias check and the offsets.
- **ERA5 reanalysis** (Hersbach et al., 2020) through the **Open-Meteo** historical weather API (Zippenfenig, 2023),
  retrieved November 2026 for the long history. The latest-forecast page fetches the most recent days from the same API.
- `data/raw/renabap_*` (the national registry of informal settlements, from the earlier project) is kept for
  reference only; nothing in this project's notebooks or dashboard reads it.

## Reproducing the results

Python 3.13. From the repository root:

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

1. The processed files are committed, so the dashboard and notebooks 02 onward run without re-pulling anything.
   To re-pull the ERA5 history: `python scripts/pull_era5.py`.
2. Run the notebooks in order (01 to 06). The kernel name used is "Python (Cordoba heat)"; any kernel from the
   environment above works. Notebook 06 downloads the Chronos-Bolt weights on first run and runs on CPU.
3. Run the dashboard: `python -m streamlit run app/app.py`.
4. To refresh the fallback snapshot used by the latest-forecast page: `python scripts/refresh_latest.py`.

## Results at a glance

Skill versus climatology + trend, mean over the 9 stations and the four test summers (higher is better, 0 means
no better than climatology + trend):

| Method | TMAX 1 day | TMAX 2 days | TMAX 3 days | TMIN 1 day | TMIN 2 days | TMIN 3 days |
|---|---|---|---|---|---|---|
| Damped persistence | 0.285 | 0.036 | 0.000 | 0.403 | 0.087 | 0.003 |
| ARIMA | 0.291 | 0.030 | -0.005 | 0.409 | 0.093 | 0.022 |
| Dynamic factor model | 0.261 | -0.019 | -0.034 | 0.380 | 0.036 | -0.052 |
| Chronos-Bolt (zero-shot) | 0.252 | -0.008 | -0.054 | 0.380 | 0.066 | -0.021 |
| Prophet | -0.011 | -0.011 | -0.011 | -0.063 | -0.063 | -0.063 |

The interpretation is on the dashboard's Overview tab and in the notebooks' interpretation sections.

## AI tools

Claude Code (Anthropic) was used throughout: it wrote the dashboard and the data-pull script and the Chronos code,
and walked me through notebooks 01 to 05 step by step while I typed, ran and checked the code. I made the modelling
decisions and wrote all interpretation text. `AI_USE_LOG.md` is the dated record of what Claude did and who wrote
what, and the dashboard's About tab has the same account. Chronos-Bolt (`amazon/chronos-bolt-small`) is the AI
forecasting model compared against the conventional methods (the course's Option A).

## References

- Servicio Meteorologico Nacional (SMN), Argentina. (2026). *Listado de estaciones meteorologicas* and *Registro de
  temperatura 365 dias*. https://datos.gob.ar/dataset/smn-listado-estaciones-meteorologicas-smn and
  https://datos.gob.ar/dataset/smn-registro-temperatura-365-dias
- Hersbach, H., et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society,
  146*(730), 1999-2049. https://doi.org/10.1002/qj.3803
- Zippenfenig, P. (2023). *Open-Meteo.com Weather API*. Zenodo. https://doi.org/10.5281/zenodo.7970649
- Neugeboren, J. (2026). *Informal Settlement Vulnerability: Final Project Report.* CSCI E-108, Harvard Extension
  School. https://github.com/jonahneu/Informal-Settlement-Vulnerability

The full reference list, including the model papers, is on the dashboard's About tab.
