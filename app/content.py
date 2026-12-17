"""All the prose shown in the dashboard lives here, so the writing is in one place.

YOU WRITE: MOTIVATION, FINDINGS, LIMITATIONS (each is empty for now; while one is empty the
dashboard shows a yellow "not written yet" box where the text will go).
CLAUDE WROTE: HOW_TO_USE, REFERENCES and AI_USE_NOTE (edit freely if anything is inaccurate).

Each value is Markdown. Use "- " bullets, **bold**, and blank lines between paragraphs.
Numbers in your text should come from the notebook outputs or the dashboard tables.
"""

MOTIVATION = "Across South and Central America, informal settlements face many vulnerabilities, " \
"and local governments do not have great ways to find detailed information about these various vulnerabilities. " \
"To bridge this gap, a friend of mine and his Urban Planning-grad student colleagues at MIT are looking to create a startup they call VISIBLE. " \
"It aims to be a territorial-intelligence platform for informal settlements. They are in the very early stages, and are using Córdoba Argentina, " \
"and Lima Peru as their pilot cities. Last semester I did a project starting to explore their goals. " \
"I did a clustering analysis on various informal settlements to compare risk profiles across various factors. In this project I will explore creating " \
"another piece towards VISIBLE's goals by creating daily heat forecasts for weather stations around Cordoba, one of their pilot cities. I will explore various " \
"statistical forecasting methods to see if any are able to beat plain seasonal climatology, and out to what time horizon. Then I will use these predictions to create " \
"a dashboard resembling one piece of what could go into the final VISIBLE platform."


FINDINGS = "I compared Damped Persistence, ARIMA, Prophet, and DFM on whether they could outperform a seasonal average plus a linear warming trend (that I label as Climatology + trend) at multiple time horizons (in days). I also compared against Chronos for the comparison against an AI/LLM forecast the project asked for. " \
"I started with Damped Persistence, as it is the simplest model, and none of the others were able to show significant improvement over it. Prophet performed the worst, actually underperforming climatology at even h = 1. DFM had positive impact at only h=1, and of lower " \
"magnitude than Damped Persistence. ARIMA performed slightly better in some cases, but worse in the cases where Damped Persistence already performed poorly. " \
"Since ARIMA is also a more complex model, I stuck with Damped Persistence for the dashboard. Also Chronos was not able to outperform Damped Persistence. See notebooks 3 through 6 for more details on rejecting each individual model. Damped Persistence clearly " \
"outperformed climatology at time horizon h = 1 (day), and only slightly outperformed it at h = 2. By h = 3, there was no improvement. Because of this I decided the dashboard will use Damped Persistence for predictions 1 and 2 days out, then use " \
" climatology beyond that point." 

# ---------------------------------------------------------------------------------------
# CLAUDE GENERATED (Overview tab, shown right under FINDINGS): skill by method, computed from
# data/processed/model_results.csv (a fixed snapshot of those results).
# ---------------------------------------------------------------------------------------
FINDINGS_TABLE = """
**Skill vs climatology + trend** (1 - MSE / MSE of climatology + trend), mean over the 9 stations and the
four test summers. Higher is better; 0 means no better than climatology + trend; negative means worse.

| Method | TMAX 1 day | TMAX 2 days | TMAX 3 days | TMIN 1 day | TMIN 2 days | TMIN 3 days |
|---|---|---|---|---|---|---|
| Damped persistence | 0.285 | 0.036 | 0.000 | 0.403 | 0.087 | 0.003 |
| ARIMA | 0.291 | 0.030 | -0.005 | 0.409 | 0.093 | 0.022 |
| Dynamic factor model | 0.261 | -0.019 | -0.034 | 0.380 | 0.036 | -0.052 |
| Chronos-Bolt (zero-shot) | 0.252 | -0.008 | -0.054 | 0.380 | 0.066 | -0.021 |
| Prophet | -0.011 | -0.011 | -0.011 | -0.063 | -0.063 | -0.063 |
"""


LIMITATIONS = """
- The ERA5 data is gridded (0.25 degree), so it has no within-city urban heat island signal.
- The bias correction rests on one year of SMN overlap (TMIN offsets are less certain), and that year overlaps the last test summer (see the leakage disclosure under Validation).
- There are only 4 test summers, and 2025 was an outlier: as the notebooks show, predictions struggled in that year.
- Aviacion Militar has no TMAX in SMN, so its offset is borrowed from the other two Cordoba-city stations.
- Chronos was run zero-shot with an untuned context length, and it was pretrained on public data that may include similar series.
- I was only able to improve predictions over a seasonal average plus a linear warming trend clearly at the 1-day horizon, marginally at 2 days, and not at all after that, even after trying many models.
- This focuses specifically on the summer season in South America since it is focused on predicting heat exposure, which is most relevant in the summer. 
"""

# ---------------------------------------------------------------------------------------
# CLAUDE WROTE (About tab, "How to use")
# ---------------------------------------------------------------------------------------
HOW_TO_USE = """
1. **Pick a station and a target** in the sidebar (TMAX is the primary result, TMIN the second).
   Everything on every tab updates.
2. **Overview** gives the motivation, the headline skill numbers for the chosen station, and the findings.
3. **Latest forecast** applies the recommended rule (damped persistence for 1-2 days ahead, climatology + trend
   after that) to the most recent observed day, fetched live. If the fetch fails it uses the last successful data and says so.
4. **Skill vs horizon** is the main chart. Each line is a forecasting method; the y-axis is skill relative to
   climatology + trend (0 means no better than the seasonal average, negative means worse). Use the
   *Methods* selector to hide or show lines, and switch the metric to RMSE or MAE in degrees C.
   Hover a point for the best and worst of the four test summers; the expander below the chart shows
   the spread across summers for one method.
5. **Forecast explorer** shows the actual forecasts against what happened for one test summer. Choose
   the summer, the horizon in days, and which methods to overlay.
6. **Methods & validation** describes the data, the rolling-origin validation, each method, and the limitations.

The backtest results are precomputed out-of-sample forecasts read from `data/processed/model_results.csv`
(no model is fit for them in the app). The Latest forecast tab fits the same simple climatology + trend model on
the history when it loads, and fetches the latest observations.
The notebooks in the project's GitHub repository (`notebooks/`, 01 to 06) produce every number shown here.
"""

# ---------------------------------------------------------------------------------------
# REFERENCES (About tab, "References"). Cite in the text with author-year parentheticals that
# match these entries, e.g. (Neugeboren, 2026) or (Hersbach et al., 2020).
# Claude drafted the bibliographic details from the project files and memory: check author
# lists, years and links before submitting.
# To cite RENABAP (the settlement registry) in your text, uncomment the entry below.
# ---------------------------------------------------------------------------------------
REFERENCES = """
**Data**
- Servicio Meteorologico Nacional (SMN), Argentina. (2026). *Listado de estaciones meteorologicas* and
  *Registro de temperatura 365 dias* (open data). Retrieved July 2026 from
  https://datos.gob.ar/dataset/smn-listado-estaciones-meteorologicas-smn and
  https://datos.gob.ar/dataset/smn-registro-temperatura-365-dias
- Hersbach, H., et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological
  Society, 146*(730), 1999-2049. https://doi.org/10.1002/qj.3803
- Zippenfenig, P. (2023). *Open-Meteo.com Weather API* (Historical Weather API, ERA5 archive). Zenodo.
  https://doi.org/10.5281/zenodo.7970649. Retrieved November 2026.

**Methods and models**
- Ansari, A. F., et al. (2024). Chronos: Learning the language of time series. *Transactions on Machine
  Learning Research.* arXiv:2403.07815. Model used: `amazon/chronos-bolt-small` (Hugging Face).
- Taylor, S. J., & Letham, B. (2018). Forecasting at scale. *The American Statistician, 72*(1), 37-45.
- Seabold, S., & Perktold, J. (2010). statsmodels: Econometric and statistical modeling with Python.
  *Proceedings of the 9th Python in Science Conference.*

**Earlier work**
- Neugeboren, J. (2026). *Informal Settlement Vulnerability: Final Project Report.* CSCI E-108, Harvard
  Extension School. https://github.com/jonahneu/Informal-Settlement-Vulnerability
"""
# RENABAP (uncomment and add to REFERENCES above if you cite the settlement registry):
# - Ministerio de Economia, Subsecretaria de Integracion Socio Urbana (Argentina). *Registro Nacional de
#   Barrios Populares (RENABAP).* Retrieved July 2026 from
#   https://datos.gob.ar/dataset/habitat-registro-nacional-barrios-populares

# ---------------------------------------------------------------------------------------
# CLAUDE WROTE (About tab, "AI tools used"). Shown after the References.
# ---------------------------------------------------------------------------------------
AI_USE_NOTE = """
**Claude Code (Anthropic)** was the only AI tool used. It contributed in two different ways.

**Written directly by Claude Code**
- The script that pulls the ERA5 history (`scripts/pull_era5.py`).
- This dashboard: the Streamlit app (`app/app.py`), the Latest forecast code (`app/live_forecast.py` and
  `scripts/refresh_latest.py`, checked against the notebook backtest predictions), plus the How-to-use text,
  this AI-use note and the reference entries in `app/content.py`.
- The Chronos code in notebook 06 (loading the model, the forecasting loop over folds, the comparison and
  the save cells), tested in a scratch script first.
- The summary-table cells in section 8 of notebooks 05 and 06, and a final pass over all notebooks that
  rewrote section descriptions and removed leftover instruction comments (no analysis code or
  interpretation text was changed).

**Guided walk-through (Claude Code explained and dictated each step; I typed, ran and checked the code)**
- Notebooks 01 to 05. Claude Code scaffolded each notebook (structure, hints, empty cells), then walked me
  through every step. It gave code snippets, which in notebooks 03 to 05 were tested in scratch scripts
  first, that I typed in, ran. It also helped debug errors and checked my outputs against independent runs of its own.

**Written by me**
- The modelling decisions: the targets and horizons, the rolling-origin validation, the heat thresholds,
  the aggregation choice, and which model to recommend.
- All interpretation text in the notebooks, and the motivation, findings and limitations text in the dashboard.
- Claude Code reviewed my drafts against the printed results and pointed out errors and typos. I made the
  corrections, apart from a few typo fixes and one one-line code fix that are recorded in the log.

**AI forecasting model (the course's Option A):** Chronos-Bolt (`amazon/chronos-bolt-small`), a pretrained
time-series foundation model, run zero-shot on CPU with no fitting on this data. At each forecast origin it
saw only the previous 512 days of the raw series up to and including that origin. It was scored on the same
folds, horizons and target dates as ARIMA, Prophet, the dynamic factor model and the baselines (notebook 06).

A dated log of what Claude Code did and who wrote what is in `AI_USE_LOG.md` in the repository.
"""
