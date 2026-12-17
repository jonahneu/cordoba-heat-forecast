"""Cordoba heat forecast dashboard (CSCI E-116 final project).

Reads precomputed rolling-origin forecasts from data/processed/model_results.csv.
No models are fit here. Run from the repo root:

    .venv/Scripts/python.exe -m streamlit run app/app.py
"""
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from content import AI_USE_NOTE, FINDINGS, FINDINGS_TABLE, HOW_TO_USE, LIMITATIONS, MOTIVATION, REFERENCES
import live_forecast as lf

RESULTS_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "model_results.csv"

METHOD_LABELS = {
    "clim": "Climatology + trend",
    "persist": "Persistence",
    "damped": "Damped persistence",
    "arima": "ARIMA",
    "prophet": "Prophet",
    "dfm": "Dynamic factor model",
    "chronos": "Chronos-Bolt (zero-shot)",
}
METHOD_ORDER = list(METHOD_LABELS.values())
TARGET_LABELS = {"tmax_c": "Daily max temperature (TMAX)", "tmin_c": "Daily min temperature (TMIN)"}
BASELINE = "Climatology + trend"
OBSERVED_LABEL = "Observed (ERA5, bias-corrected)"
# One color per method, used by every chart so a method looks the same everywhere.
METHOD_COLORS = {
    "Climatology + trend": "#7f7f7f",
    "Persistence": "#9ecae1",
    "Damped persistence": "#d62728",
    "ARIMA": "#ff7f0e",
    "Prophet": "#2ca02c",
    "Dynamic factor model": "#9467bd",
    "Chronos-Bolt (zero-shot)": "#8c564b",
}
LEGEND = alt.Legend(orient="bottom", columns=4, labelLimit=320, title=None)

st.set_page_config(page_title="Cordoba heat forecast", layout="wide")

# Tighter layout: less padding and smaller gaps between elements (base font size is set in .streamlit/config.toml).
st.markdown(
    """
    <style>
    [data-testid="stMainBlockContainer"] {padding: 3.4rem 2.5rem 1rem 2.5rem;}
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap: 0.7rem;}
    h1 {font-size: 2rem !important; line-height: 1.3 !important; padding: 0.2rem 0 0.3rem 0 !important;}
    h2, h3 {padding: 0.3rem 0 0.3rem 0 !important;}
    </style>
    """,
    unsafe_allow_html=True,
)


def show_chart(chart, **kwargs):
    """Altair chart with slightly larger axis and legend text."""
    chart = chart.configure_axis(labelFontSize=14, titleFontSize=15).configure_legend(labelFontSize=14, titleFontSize=15)
    st.altair_chart(chart, **kwargs)


@st.cache_data(show_spinner="Loading forecasts...")
def load_results() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_PATH, parse_dates=["date"])
    df["method"] = df["method"].map(METHOD_LABELS)
    df["err"] = df["y_pred"] - df["y_true"]
    df["abs_err"] = df["err"].abs()
    df["sq_err"] = df["err"] ** 2
    return df


@st.cache_data(show_spinner=False)
def skill_table(df: pd.DataFrame, station: str, target: str) -> pd.DataFrame:
    """Per fold x method x horizon RMSE/MAE and MSE skill vs climatology (as in the notebooks)."""
    sub = df[(df["station"] == station) & (df["target"] == target)]
    g = sub.groupby(["fold", "method", "h"], observed=True)
    out = g.agg(mae=("abs_err", "mean"), mse=("sq_err", "mean"), n=("err", "size")).reset_index()
    out["rmse"] = np.sqrt(out["mse"])
    base = out.loc[out["method"] == BASELINE, ["fold", "h", "mse"]].rename(columns={"mse": "mse_clim"})
    out = out.merge(base, on=["fold", "h"])
    out["skill"] = 1 - out["mse"] / out["mse_clim"]  # same definition as the notebooks
    return out.drop(columns=["mse", "mse_clim"])


@st.cache_data(show_spinner=False)
def load_live_inputs():
    hist = pd.read_csv(lf.HISTORY_PATH, parse_dates=["date"])
    return hist, pd.read_csv(lf.STATIONS_PATH), pd.read_csv(lf.OFFSETS_PATH)


@st.cache_data(show_spinner=False)
def fit_for(station: str, target: str) -> dict:
    hist, _, _ = load_live_inputs()
    return lf.fit_station(hist, station, target)


@st.cache_data(show_spinner=False)
def bands_for(station: str, target: str, _results: pd.DataFrame) -> pd.DataFrame:
    return lf.backtest_bands(_results, station, target)


def show_text(text: str, name: str) -> None:
    """Show prose from content.py, or a visible placeholder while it is still empty."""
    if text.strip():
        st.markdown(text)
    else:
        st.warning(f"Not written yet: add the text for {name} in app/content.py.")


def summarize_over_folds(tab: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Mean and min/max across the four test summers (the plan reports mean and spread)."""
    return (
        tab.groupby(["method", "h"])[metric]
        .agg(mean="mean", lo="min", hi="max")
        .reset_index()
    )


df = load_results()
all_methods = [m for m in METHOD_ORDER if m in set(df["method"])]

# ---------------------------------------------------------------- header and navigation
st.title("Cordoba heat forecast: where does statistical skill run out?")
st.write(
    "How far ahead can daily temperature forecasts for Cordoba beat a simple seasonal climatology? "
    "Everything below is out-of-sample: four test summers, seven forecasting methods, same folds and horizons."
)

PAGES = ["Overview", "Latest forecast", "Skill vs horizon", "Forecast explorer", "Methods & validation", "About"]
PAGES_WITH_CONTROLS = {"Overview", "Latest forecast", "Skill vs horizon", "Forecast explorer"}
nav = st.segmented_control("Page", PAGES, default=PAGES[0], key="page", label_visibility="collapsed")
page = nav or st.session_state.get("_last_page", PAGES[0])  # clicking the active page again must not blank the app
st.session_state["_last_page"] = page

# The station and target live in session state so they survive the pages that hide the controls.
stations = sorted(df["station"].unique())
st.session_state.setdefault("station_choice", "CORDOBA AERO" if "CORDOBA AERO" in stations else stations[0])
st.session_state.setdefault("target_choice", list(TARGET_LABELS)[0])
if page in PAGES_WITH_CONTROLS:
    with st.sidebar:
        st.header("Controls")
        st.session_state["station_choice"] = st.selectbox("Station", stations, index=stations.index(st.session_state["station_choice"]))
        st.session_state["target_choice"] = st.radio(
            "Target", list(TARGET_LABELS), index=list(TARGET_LABELS).index(st.session_state["target_choice"]),
            format_func=TARGET_LABELS.get, help="TMAX is the primary result.",
        )
        st.caption(
            "Forecasts are rolling-origin: models are trained through Nov 30 of each year, "
            "then forecast every day of the following Dec-Feb summer. Test summers: 2022-23 to 2025-26."
        )
station = st.session_state["station_choice"]
target = st.session_state["target_choice"]

# ---------------------------------------------------------------- overview
if page == "Overview":
    st.subheader("Why this matters")
    show_text(MOTIVATION, "MOTIVATION")

    st.subheader("How far ahead can a forecast beat the seasonal average?")
    overview_skill = summarize_over_folds(skill_table(df, station, target), "skill")
    damped = overview_skill[overview_skill["method"] == "Damped persistence"].set_index("h")["mean"]
    metric_cols = st.columns(3)
    for col, days in zip(metric_cols, [1, 2, 3]):
        if days in damped.index:
            col.metric(f"Damped persistence, {days} day{'s' if days > 1 else ''} ahead", f"{round(damped[days], 2) + 0.0:.2f}")
    st.caption(
        f"Skill = 1 - MSE / MSE of climatology + trend, mean over the four test summers, for {station.title()} "
        f"({TARGET_LABELS[target]}). 0 means no better than the seasonal average; 1 would be a perfect forecast. "
        "Change the station or target in the sidebar."
    )

    st.subheader("What I found")
    show_text(FINDINGS, "FINDINGS")
    st.markdown(FINDINGS_TABLE)

# ---------------------------------------------------------------- latest forecast
if page == "Latest forecast":
    st.subheader("Latest forecast")
    st.write(
        "The rule the backtest supports, applied to the most recent observed day: **damped persistence for 1-2 days ahead, "
        "climatology + trend beyond that.** The shaded band is the range that held 80% of the time in the backtest."
    )
    hist_live, stations_live, offsets_live = load_live_inputs()
    with st.spinner("Fetching the latest observations..."):
        obs, status = lf.get_observations(station, hist_live, stations_live, offsets_live)
    as_of = pd.Timestamp(status["as_of"])
    age_days = (lf._today_local() - as_of).days
    if status["source"] == "live":
        st.success(f"Latest observation: {as_of:%a %d %b %Y}, fetched live from Open-Meteo.")
    else:
        st.warning(
            f"The live fetch did not work ({status['message'] or 'no details'}). Using the {status['source']}: "
            f"the latest observation there is {as_of:%a %d %b %Y}."
        )
    if age_days > 1:
        st.info(
            f"That observation is {age_days} days old, so the first {age_days - 1} forecast day(s) below are already in the past."
        )

    fit_live = fit_for(station, target)
    fc = lf.forecast_table(fit_live, obs, target)
    info = dict(fc.attrs)
    fc = fc.merge(bands_for(station, target, df), on="h")
    fc["lower"] = fc["forecast"] + fc["lo"]
    fc["upper"] = fc["forecast"] + fc["hi"]

    m1, m2, m3 = st.columns(3)
    m1.metric(f"Observed {as_of:%d %b}", f"{info['y_origin']:.1f} C")
    m2.metric("Climatology + trend for that day", f"{info['clim_origin']:.1f} C", delta=f"{info['anomaly']:+.1f} C anomaly", delta_color="off")
    first = fc.iloc[0]
    m3.metric(f"Forecast for {first['date']:%a %d %b}", f"{first['forecast']:.1f} C", delta=f"80% range {first['lower']:.1f} to {first['upper']:.1f}", delta_color="off", delta_arrow="off")

    series_names = ["Observed", "Forecast", "Climatology + trend"]
    recent = obs.dropna(subset=[target]).tail(14)[["date", target]].rename(columns={target: "value"}).assign(series=series_names[0])
    fcast = fc[["date", "forecast"]].rename(columns={"forecast": "value"}).assign(series=series_names[1])
    clim_line = fc[["date", "climatology"]].rename(columns={"climatology": "value"}).assign(series=series_names[2])
    lines_df = pd.concat([recent, fcast, clim_line], ignore_index=True)
    band = alt.Chart(fc).mark_area(opacity=0.18, color="#d62728").encode(x="date:T", y="lower:Q", y2="upper:Q")
    lines = (
        alt.Chart(lines_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title="Date", axis=alt.Axis(format="%d %b", labelAngle=0, tickCount=8)),
            y=alt.Y("value:Q", title="deg C", scale=alt.Scale(zero=False)),
            color=alt.Color(
                "series:N", title=None, legend=LEGEND,
                scale=alt.Scale(domain=series_names, range=["#333333", "#d62728", "#7f7f7f"]),
            ),
            strokeDash=alt.StrokeDash("series:N", legend=None, scale=alt.Scale(domain=series_names, range=[[1, 0], [1, 0], [4, 4]])),
            tooltip=["series", alt.Tooltip("date:T"), alt.Tooltip("value:Q", format=".1f")],
        )
    )
    show_chart(alt.layer(band, lines).properties(height=380), width="stretch")

    table = fc[["date", "h", "forecast", "lower", "upper", "method"]].copy()
    table["date"] = table["date"].dt.strftime("%a %d %b")
    table = table.rename(columns={"h": "Days ahead", "date": "Date", "forecast": "Forecast (C)", "lower": "80% low", "upper": "80% high", "method": "Method used"})
    with st.expander("Show the forecast table"):
        st.dataframe(table.round(1), hide_index=True, width="stretch")

    st.caption(
        f"Damping factor for this station and target: rho = {info['rho']:.2f} (lag-1 autocorrelation of Dec-Feb anomalies). "
        "The damping factor and the ranges come from the Dec-Feb backtests, so this page is most reliable in summer. "
        "The backtest used ERA5; the most recent days come from Open-Meteo's real-time estimate, which differs from ERA5 by roughly 1 C on a typical day, "
        "so skill on live data may be a little lower. This is a statistical demonstration, not an official forecast; use the national weather service for decisions."
    )

# ---------------------------------------------------------------- skill vs horizon
if page == "Skill vs horizon":
    tab = skill_table(df, station, target)
    metric = st.radio(
        "Metric",
        ["skill", "rmse", "mae"],
        horizontal=True,
        format_func={"skill": "Skill vs climatology (higher is better)", "rmse": "RMSE (deg C)", "mae": "MAE (deg C)"}.get,
    )
    chosen = st.multiselect("Methods", all_methods, default=[m for m in all_methods if m not in (BASELINE, "Persistence")] if metric == "skill" else all_methods)
    summ = summarize_over_folds(tab, metric)
    summ = summ[summ["method"].isin(chosen)]

    horizons = sorted(summ["h"].unique())
    base = alt.Chart(summ).encode(
        x=alt.X("h:O", title="Forecast horizon (days ahead)", sort=horizons, axis=alt.Axis(labelAngle=0)),
        color=alt.Color("method:N", title=None, scale=alt.Scale(domain=list(METHOD_COLORS), range=list(METHOD_COLORS.values())), legend=LEGEND),
    )
    lines = base.mark_line(point=True).encode(
        y=alt.Y("mean:Q", title={"skill": "Skill (1 - MSE / MSE of climatology)", "rmse": "RMSE (deg C)", "mae": "MAE (deg C)"}[metric]),
        tooltip=["method", "h", alt.Tooltip("mean:Q", format=".3f", title="mean over folds"),
                 alt.Tooltip("lo:Q", format=".3f", title="worst fold" if metric == "skill" else "best fold"),
                 alt.Tooltip("hi:Q", format=".3f", title="best fold" if metric == "skill" else "worst fold")],
    )
    layers = [lines]
    if metric == "skill":
        layers.append(alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="gray").encode(y="y:Q"))
    show_chart(alt.layer(*layers).properties(height=420), width="stretch")
    st.caption(
        "Lines are the mean over the four test summers. Skill of 0 means no better than climatology + trend; "
        "negative means worse. Hover for the best and worst summer. Raw persistence (add it in the Methods box) is hidden by default: "
        "it sits around -0.7 to -0.9 beyond day 1 and would flatten the other lines."
    )

    with st.expander("Show the table"):
        wide = summ.pivot(index="method", columns="h", values="mean").reindex([m for m in all_methods if m in chosen])
        st.dataframe(wide.round(3), width="stretch")

    with st.expander("Spread across test summers for one method"):
        pick = st.selectbox("Method", [m for m in all_methods if m != BASELINE], key="spread_method")
        per_fold = tab[tab["method"] == pick]
        fold_chart = (
            alt.Chart(per_fold)
            .mark_line(point=True)
            .encode(
                x=alt.X("h:O", title="Horizon (days)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(f"{metric}:Q", title=metric),
                color=alt.Color("fold:N", title="Summer starting Dec of"),
                tooltip=["fold", "h", alt.Tooltip(f"{metric}:Q", format=".3f")],
            )
            .properties(height=300)
        )
        show_chart(fold_chart, width="stretch")

# ---------------------------------------------------------------- forecast explorer
if page == "Forecast explorer":
    sub = df[(df["station"] == station) & (df["target"] == target)]
    st.write(
        "Backtest forecasts against what happened, for one test summer. Move the horizon slider to change how many days "
        "ahead each forecast was made. Damped persistence follows the day-to-day swings a little at 1 day and has "
        "settled almost onto the climatology + trend line by about 3 days; the table under the chart gives each method's error at the chosen horizon."
    )
    c1, c2 = st.columns(2)
    fold = c1.selectbox("Test summer (Dec of)", sorted(sub["fold"].unique()), index=0)
    h = c2.select_slider("Horizon (days ahead)", sorted(sub["h"].unique()), value=1)
    methods_shown = st.multiselect("Methods to overlay", [m for m in all_methods], default=["Climatology + trend", "Damped persistence"], key="explore_methods")

    view = sub[(sub["fold"] == fold) & (sub["h"] == h) & (sub["method"].isin(methods_shown))]
    truth = (
        sub[(sub["fold"] == fold) & (sub["h"] == h)]
        .drop_duplicates("date")[["date", "y_true"]]
        .assign(series=OBSERVED_LABEL)
        .rename(columns={"y_true": "value"})
    )
    preds = view[["date", "method", "y_pred"]].rename(columns={"method": "series", "y_pred": "value"})
    plot_df = pd.concat([truth, preds], ignore_index=True)
    line_chart = (
        alt.Chart(plot_df)
        .mark_line()
        .encode(
            x=alt.X("date:T", title="Date being forecast"),
            y=alt.Y("value:Q", title="deg C", scale=alt.Scale(zero=False)),
            color=alt.Color("series:N", title=None, scale=alt.Scale(domain=[OBSERVED_LABEL] + list(METHOD_COLORS), range=["#222222"] + list(METHOD_COLORS.values())), legend=LEGEND),
            strokeWidth=alt.condition(alt.datum.series == OBSERVED_LABEL, alt.value(3), alt.value(1.5)),
            tooltip=["series", "date:T", alt.Tooltip("value:Q", format=".1f")],
        )
        .properties(height=420)
    )
    show_chart(line_chart, width="stretch")
    st.caption(f"Each point is the forecast made {h} day(s) earlier for the date shown.")

    # Errors for this summer and horizon, so the slider changes numbers even when the lines overlap.
    fh = sub[(sub["fold"] == fold) & (sub["h"] == h)]
    err = fh.groupby("method", observed=True).agg(
        mse=("sq_err", "mean"), mae=("abs_err", "mean"), days=("err", "size")
    )
    err["rmse"] = np.sqrt(err["mse"])
    err["skill"] = 1 - err["mse"] / err.loc[BASELINE, "mse"]
    keep = [m for m in METHOD_ORDER if m in err.index and (m in methods_shown or m == BASELINE)]
    err_table = err.loc[keep, ["rmse", "mae", "skill"]].rename(
        columns={"rmse": "RMSE (C)", "mae": "MAE (C)", "skill": "Skill vs climatology + trend"}
    )
    err_table.index.name = f"Summer {fold}-{str(fold + 1)[2:]}, {h} day(s) ahead"
    st.dataframe(err_table.round(3), width="stretch")

# ---------------------------------------------------------------- methods & validation
if page == "Methods & validation":
    st.subheader("Data")
    st.markdown(
        "- **Observations:** ERA5 reanalysis (Hersbach et al., 2020) via the Open-Meteo archive (Zippenfenig, 2023), daily TMAX/TMIN at the 9 SMN station locations, "
        "bias-corrected with a constant per-station offset estimated against one year of SMN station readings (Servicio Meteorologico Nacional, 2026).\n"
        "- **Latest forecast tab:** the most recent days are fetched live from the same Open-Meteo archive (its real-time estimate, bias-corrected with the same offsets). If the fetch fails, the page falls back to the last successful fetch, then a saved snapshot, then the end of the ERA5 history.\n"
        "- **Caveat:** ERA5 is gridded (0.25 degree), not station data, so it cannot see within-city urban heat islands."
    )
    st.subheader("Validation")
    st.markdown(
        "- **Rolling origin, expanding window.** For each of four summers, models are trained through Nov 30 and "
        "forecast every origin day in Dec-Feb at horizons 1, 2, 3, 5, 7 and 14 days. Parameters are fixed per fold; "
        "state is updated with observed data.\n"
        "- **Skill** = 1 - MSE(model) / MSE(climatology + trend), by horizon (the same definition as in the notebooks). Results are the mean over the four summers.\n"
        "- **Leakage disclosure:** the bias offsets were estimated on a window that overlaps the last test summer. "
        "A constant per-station shift moves all models equally, so rankings and errors are unaffected; only absolute levels in deg C are."
    )
    st.subheader("Methods")
    st.markdown(
        "| Method | Idea |\n|---|---|\n"
        "| Climatology + trend | Day-of-year harmonics plus a linear trend. The benchmark every other method must beat. |\n"
        "| Persistence | Tomorrow equals today. |\n"
        "| Damped persistence | Climatology plus today's anomaly decayed by the lag-1 autocorrelation to the power h. |\n"
        "| ARIMA | ARIMA on the deseasonalized anomaly. |\n"
        "| Prophet | Additive trend plus seasonality model (Taylor & Letham, 2018). |\n"
        "| Dynamic factor model | One common factor across the station anomalies. |\n"
        "| Chronos-Bolt | Pretrained foundation model, zero-shot, no fine-tuning (Ansari et al., 2024). |"
    )
    st.subheader("Limitations")
    show_text(LIMITATIONS, "LIMITATIONS")

# ---------------------------------------------------------------- about
if page == "About":
    st.subheader("How to use this dashboard")
    st.markdown(HOW_TO_USE)
    st.subheader("References")
    st.markdown(REFERENCES)
    st.subheader("AI tools used")
    st.markdown(AI_USE_NOTE)
