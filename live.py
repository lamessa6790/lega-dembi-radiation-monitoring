from __future__ import annotations

import base64
import csv
import json
import math
import random
import zipfile
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ============================================================
# 1. CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="Lega Dembi Radiation Monitoring",
    page_icon="☢️",
    layout="wide",
)

PROJECT_DIR = Path(__file__).resolve().parent
ZIP_PATH = PROJECT_DIR / "Radiation_Monitoring_Complete.zip"
#ZIP_PATH = PROJECT_DIR / "solar-radiation-monitoring-v2 (2).zip"
# YOUR EXISTING BACKGROUND IMAGE
BACKGROUND_NAME = "lega_dembi_animated_background_slow1"
IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".webp"]

BACKGROUND_PATH = next(
    (
        PROJECT_DIR / f"{BACKGROUND_NAME}{ext}"
        for ext in IMAGE_EXTENSIONS
        if (PROJECT_DIR / f"{BACKGROUND_NAME}{ext}").exists()
    ),
    None,
)

CSV_PATH = PROJECT_DIR / "radiation_simulation_log.csv"

SAMPLE_TIME = 10
DEAD_TIME = 0.00012
LOW_BATTERY = 3.50
CRITICAL_BATTERY = 3.25
ALERT_Z = 5.0
WATCH_Z = 3.0
#MAX_POINTS = 120
MAX_POINTS = 60
random.seed(42)
np.random.seed(42)

# ============================================================
# 2. LOAD BACKGROUND IMAGE
# ============================================================
if BACKGROUND_PATH is not None:
    image_bytes = BACKGROUND_PATH.read_bytes()
    background_b64 = base64.b64encode(image_bytes).decode("ascii")

    image_mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }[BACKGROUND_PATH.suffix.lower()]

    background_css = f'url("data:{image_mime};base64,{background_b64}")'
else:
    background_css = "linear-gradient(135deg, #030c18, #071b2b 55%, #061321)"

st.markdown(
f"""
<style>
/* The existing Lega Dembi image is the page background. */
.stApp {{
    background-image:
        linear-gradient(rgba(2, 12, 25, 0.38), rgba(2, 12, 25, 0.42)),
        {background_css};
    background-size: cover;
    background-position: center center;
    background-repeat: no-repeat;
    background-attachment: fixed;
}}

/* Keep the page and content containers transparent. */
.block-container,
div[data-testid="stAppViewContainer"],
div[data-testid="stMain"],
div[data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
}}

/* Remove card-like rectangles around readings, charts, tables and expanders. */
div[data-testid="stMetric"],
div[data-testid="stExpander"],
div[data-testid="stDataFrame"],
div[data-testid="stTable"],
div[data-testid="stPlotlyChart"],
div[data-testid="stVerticalBlockBorderWrapper"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
}}

/* Make the sidebar readable without creating a solid black panel. */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div {{
    background: rgba(2, 12, 25, 0.28) !important;
}}

/* Typography */
html, body, [class*="st-"] {{
    font-family: "Agency FB", "Arial Narrow", sans-serif;
    color: #ffffff;
}}

h1, h2, h3, h4, p, label, [data-testid="stMetricLabel"],
[data-testid="stMetricValue"], [data-testid="stMetricDelta"] {{
    color: #ffffff !important;
    text-shadow: 0 1px 5px rgba(0, 0, 0, 0.95);
}}

/* Plotly charts: transparent surface. */
div[data-testid="stPlotlyChart"] iframe {{
    background: transparent !important;
}}

/* Streamlit's dataframe surface. */
div[data-testid="stDataFrame"] > div {{
    background: transparent !important;
}}

div[data-testid="stDataFrame"] canvas {{
    background: transparent !important;
}}

/* Subtle separators only. */
hr {{
    border-color: rgba(255, 255, 255, 0.22) !important;
}}

/* Controls remain visible over the image. */
.stButton button, .stDownloadButton button {{
    background: rgba(0, 35, 55, 0.62) !important;
    color: #ffffff !important;
    border: 1px solid rgba(0, 220, 255, 0.72) !important;
    border-radius: 9px !important;
}}

.stApp::before, .stApp::after {{
    content: none !important;
}}
</style>
""",
    unsafe_allow_html=True,
)

st.title("☢️ Solar Powered Radiation Monitoring System")
st.caption(
    "Radiation detection and environmental monitoring for rural communities "
    "| Lega Dembi, Shakiso, Ethiopia"
)

# ============================================================
# 3. LOAD PROJECT ZIP
# ============================================================
@st.cache_data
def load_zip_information():
    if not ZIP_PATH.exists():
        return [], {}, [], "Project ZIP not found. Check the ZIP_PATH setting."

    try:
        with zipfile.ZipFile(ZIP_PATH, "r") as archive:
            bom = json.loads(archive.read("specs/bom.json").decode("utf-8"))
            wiring = json.loads(archive.read("wiring/wiring.json").decode("utf-8"))

            sample_rows = list(
                csv.DictReader(
                    archive.read("sample_data/sample_log.csv")
                    .decode("utf-8")
                    .splitlines()
                )
            )

        return bom, wiring, sample_rows, "Project files loaded successfully."

    except Exception as error:
        return [], {}, [], f"Project ZIP loading error: {error}"


BOM, WIRING, SAMPLE_DATA, ZIP_MESSAGE = load_zip_information()

with st.expander("Project Files and Configuration"):
    st.write(ZIP_MESSAGE)

    a, b, c = st.columns(3)

    a.metric(
        "Hardware components",
        len(BOM) if isinstance(BOM, list) else len(BOM)
    )

    connections = WIRING.get("connections", []) if isinstance(WIRING, dict) else []

    b.metric("Wiring entries", len(connections))
    c.metric("Sample records", len(SAMPLE_DATA))


# ============================================================
# 4. RADIONUCLIDE RESEARCH DATA (LITERATURE, NOT LIVE CPM)
# ============================================================
st.header("Lega Dembi Natural Radionuclides")

st.caption(
    "Published soil activity concentrations. These are research reference values, "
    "not live ESP32 measurements."
)

isotope_data = pd.DataFrame({
    "Radionuclide": ["U-238", "Ra-226", "Th-232", "K-40"],
    "Activity": [25.73, 23.87, 52.50, 391.62],
    "Uncertainty": [0.47, 0.70, 1.80, 11.35],
    "Source": [
        "2022 research version",
        "2023 peer-reviewed study",
        "2023 peer-reviewed study",
        "2023 peer-reviewed study"
    ],
})

isotope_symbols = {
    "U-238": "²³⁸U",
    "Ra-226": "²²⁶Ra",
    "Th-232": "²³²Th",
    "K-40": "⁴⁰K"
}

cols = st.columns(4)

for col, (_, item) in zip(cols, isotope_data.iterrows()):
    col.metric(
        isotope_symbols[item["Radionuclide"]],
        f'{item["Activity"]:.2f} Bq/kg',
        f'± {item["Uncertainty"]:.2f}'
    )

fig_iso = go.Figure()

fig_iso.add_trace(go.Bar(
    x=isotope_data["Radionuclide"],
    y=isotope_data["Activity"],
    error_y=dict(
        type="data",
        array=isotope_data["Uncertainty"],
        visible=True,
        color="#e0f2fe"
    ),
    marker_color=["#38bdf8", "#a78bfa", "#34d399", "#fbbf24"],
    text=[
        f"{v:.2f} ± {e:.2f}"
        for v, e in zip(
            isotope_data["Activity"],
            isotope_data["Uncertainty"]
        )
    ],
    textposition="outside",
    showlegend=False,
    hovertemplate="<b>%{x}</b><br>Activity: %{y:.2f} Bq/kg<extra></extra>",
))

fig_iso.update_layout(
    title="Natural radionuclide activity at Lega Dembi",
    template="plotly_dark",
    height=430,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(
        family="Agency FB, Arial Narrow",
        color="#ffffff",
        size=16
    ),
    yaxis_title="Activity concentration (Bq/kg)",
    xaxis_title="Radionuclide",
    margin=dict(t=75, b=50, l=60, r=35),
    bargap=0.38,
)

fig_iso.update_xaxes(
    tickfont=dict(color="#ffffff"),
    title_font=dict(color="#ffffff")
)

fig_iso.update_yaxes(
    gridcolor="rgba(255,255,255,0.22)",
    tickfont=dict(color="#ffffff"),
    title_font=dict(color="#ffffff")
)

st.plotly_chart(fig_iso, width="stretch")

with st.expander("Research Data and Scientific Notes"):

    st.dataframe(isotope_data, width="stretch")

    st.warning(
        "U-238 is taken from the earlier 2022 research version. Ra-226, Th-232 "
        "and K-40 are from the 2023 peer-reviewed study. These values do not "
        "represent one common measurement campaign."
    )

    st.markdown(
        "Sources: Yachiso, Chaubey & Turi (2023), "
        "[2023 publication](https://doi.org/10.1080/10256016.2023.2273287). "
        "U-238 reference: "
        "[2022 research version](https://doi.org/10.21203/rs.3.rs-1934846/v1)."
    )


# ============================================================
# 5. SIMULATION ENGINE
# ============================================================
class RadiationMonitoringSystem:

    def __init__(self):

        self.time = 0
        self.temperature = 22.0
        self.humidity = 65.0
        self.battery = 4.05

        self.solar_power = True
        self.wifi = False
        self.running = False

        self.radiation_source = "BACKGROUND"
        self.source_cpm = 24.0
        self.baseline = 24.0
        self.baseline_samples = []

        self.raw_cpm = 0.0
        self.corrected_cpm = 0.0
        self.z_score = 0.0

        self.status = "NORMAL"
        self.led = "GREEN"
        self.buzzer = False

        self.total_alerts = 0

        self.time_history = deque(maxlen=MAX_POINTS)
        self.raw_history = deque(maxlen=MAX_POINTS)
        self.corrected_history = deque(maxlen=MAX_POINTS)
        self.temperature_history = deque(maxlen=MAX_POINTS)
        self.humidity_history = deque(maxlen=MAX_POINTS)
        self.battery_history = deque(maxlen=MAX_POINTS)

        self.event_log = []
        self.records = []
        self.last_status = None

    def log_event(self, message):

        self.event_log.append(
            f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
        )

        self.event_log = self.event_log[-20:]

    def set_source(self, source):

        profiles = {
            "BACKGROUND": 24,
            "CHECK SOURCE": 180,
            "HIGH RADIATION": 800,
            "EXTREME RADIATION": 2400
        }

        if source in profiles:

            self.radiation_source = source
            self.source_cpm = profiles[source]

            self.log_event(f"Radiation source changed to {source}")

    def simulate_detector(self):

        true_cps = self.source_cpm / 60.0

        observed_cps = true_cps / (1 + true_cps * DEAD_TIME)

        counts = np.random.poisson(observed_cps * SAMPLE_TIME)

        self.raw_cpm = counts * 60.0 / SAMPLE_TIME

        measured_cps = self.raw_cpm / 60.0

        denominator = 1 - measured_cps * DEAD_TIME

        self.corrected_cpm = (
            measured_cps / denominator
        ) * 60 if denominator > 0.05 else self.raw_cpm

    def simulate_environment(self):

        self.temperature = max(
            10,
            min(45, self.temperature + random.uniform(-0.25, 0.25))
        )

        self.humidity = max(
            20,
            min(95, self.humidity + random.uniform(-0.7, 0.7))
        )

    def simulate_power(self):

        self.battery += 0.0015 if self.solar_power else -0.0008

        self.battery -= 0.0003

        self.battery = max(3.0, min(4.2, self.battery))

    def analyze_radiation(self):

        if (
            self.radiation_source == "BACKGROUND"
            and len(self.baseline_samples) < 30
        ):

            self.baseline_samples.append(self.corrected_cpm)

            self.baseline = float(np.mean(self.baseline_samples))

        std = (
            max(
                float(np.std(self.baseline_samples)),
                math.sqrt(max(self.baseline, 1))
            )
            if len(self.baseline_samples) >= 10
            else math.sqrt(max(self.baseline, 1))
        )

        self.z_score = (
            self.corrected_cpm - self.baseline
        ) / max(std, 1)

        if self.battery <= CRITICAL_BATTERY:
            self.status = "POWER CRITICAL"

        elif self.z_score >= ALERT_Z:
            self.status = "ALERT"

        elif self.z_score >= WATCH_Z:
            self.status = "WATCH"

        elif self.battery < LOW_BATTERY:
            self.status = "LOW BATTERY"

        else:
            self.status = "NORMAL"

        if self.status == "ALERT":

            self.led, self.buzzer = "RED", True

        elif self.status in (
            "WATCH",
            "LOW BATTERY",
            "POWER CRITICAL"
        ):

            self.led, self.buzzer = "AMBER", False

        else:

            self.led, self.buzzer = "GREEN", False

        if self.status != self.last_status:

            self.log_event(f"System status: {self.status}")

            if self.status == "ALERT":
                self.total_alerts += 1

            self.last_status = self.status

    def update(self):

        self.time += SAMPLE_TIME

        self.simulate_detector()
        self.simulate_environment()
        self.simulate_power()
        self.analyze_radiation()

        self.time_history.append(self.time / 60)
        self.raw_history.append(self.raw_cpm)
        self.corrected_history.append(self.corrected_cpm)
        self.temperature_history.append(self.temperature)
        self.humidity_history.append(self.humidity)
        self.battery_history.append(self.battery)

        self.records.append({

            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "time_seconds": self.time,
            "radiation_source": self.radiation_source,
            "raw_cpm": round(self.raw_cpm, 2),
            "corrected_cpm": round(self.corrected_cpm, 2),
            "baseline_cpm": round(self.baseline, 2),
            "z_score": round(self.z_score, 2),
            "temperature_c": round(self.temperature, 2),
            "humidity_percent": round(self.humidity, 2),
            "battery_voltage": round(self.battery, 3),
            "solar_charging": self.solar_power,
            "wifi": self.wifi,
            "status": self.status,
            "led": self.led,
            "buzzer": self.buzzer,

        })


# ============================================================
# 6. SESSION STATE AND SIDEBAR CONTROLS
# ============================================================
if "system" not in st.session_state:

    st.session_state.system = RadiationMonitoringSystem()

system = st.session_state.system

st.sidebar.title("Simulation Controls")

st.sidebar.caption("SIMULATED ENVIRONMENT — NOT LIVE HARDWARE")

start_col, pause_col = st.sidebar.columns(2)

if start_col.button("Start", width="stretch"):

    if not system.running:

        system.running = True
        system.log_event("Simulation started")

if pause_col.button("Pause", width="stretch"):

    if system.running:

        system.running = False
        system.log_event("Simulation paused")

if st.sidebar.button("Reset Simulation", width="stretch"):

    st.session_state.system = RadiationMonitoringSystem()

    st.rerun()

source_options = [
    "BACKGROUND",
    "CHECK SOURCE",
    "HIGH RADIATION",
    "EXTREME RADIATION"
]

selected_source = st.sidebar.selectbox(
    "Radiation source level",
    source_options,
    index=source_options.index(system.radiation_source),
)

if selected_source != system.radiation_source:

    system.set_source(selected_source)

solar_choice = st.sidebar.toggle(
    "Solar charging",
    value=system.solar_power
)

if solar_choice != system.solar_power:

    system.solar_power = solar_choice

    system.log_event(
        "Solar charging enabled"
        if solar_choice
        else "Solar charging disabled"
    )

wifi_choice = st.sidebar.toggle(
    "Wi-Fi connection",
    value=system.wifi
)

if wifi_choice != system.wifi:

    system.wifi = wifi_choice

    system.log_event(
        "Wi-Fi connected"
        if wifi_choice
        else "Wi-Fi disconnected"
    )

st.sidebar.caption(
    "Radiation source profiles are illustrative simulation inputs."
)

st.sidebar.caption("Background image: Lega Dembi.")


# ============================================================
# 7. LIVE DASHBOARD IN A FRAGMENT
# ============================================================
#@st.fragment(run_every=5)
@st.fragment(run_every=1)
def live_dashboard():

    if system.running:

        system.update()

    st.header("System Monitoring")

    status_symbol = {
        "NORMAL": "🟢",
        "WATCH": "🟠",
        "ALERT": "🔴",
        "LOW BATTERY": "🟠",
        "POWER CRITICAL": "🔴",
    }

    st.subheader(
        f'{status_symbol.get(system.status, "⚪")} '
        f"System Status: {system.status}"
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Radiation", f"{system.raw_cpm:.1f} CPM")
    c2.metric("Corrected CPM", f"{system.corrected_cpm:.1f}")
    c3.metric("Battery", f"{system.battery:.2f} V")
    c4.metric("Recorded alerts", system.total_alerts)

    c5, c6, c7, c8 = st.columns(4)

    c5.metric("Temperature", f"{system.temperature:.1f} °C")
    c6.metric("Humidity", f"{system.humidity:.1f}%")
    c7.metric("Z-score", f"{system.z_score:.2f}")
    c8.metric("LED indicator", system.led)

    # --------------------------------------------------------
    # RADIATION DETECTOR RESPONSE
    # --------------------------------------------------------
    st.header("Radiation Detector Response")

    fig_rad = go.Figure()

    fig_rad.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.raw_history),
        mode="lines",
        line=dict(color="rgba(56,189,248,0.18)", width=10),
        hoverinfo="skip",
        showlegend=False
    ))

    fig_rad.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.raw_history),
        name="Raw CPM",
        mode="lines",
        line=dict(color="#38bdf8", width=2.5)
    ))

    fig_rad.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.corrected_history),
        mode="lines",
        line=dict(color="rgba(52,211,153,0.18)", width=10),
        hoverinfo="skip",
        showlegend=False
    ))

    fig_rad.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.corrected_history),
        name="Corrected CPM",
        mode="lines",
        line=dict(color="#34d399", width=2.5)
    ))

    fig_rad.add_hline(
        y=system.baseline,
        line_dash="dash",
        line_color="#fbbf24",
        annotation_text="Background baseline",
        annotation_font_color="#fbbf24"
    )

    fig_rad.update_layout(
        template="plotly_dark",
        height=420,
        title="Radiation count rate over time",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Agency FB, Arial Narrow",
            color="#ffffff",
            size=15
        ),
        xaxis_title="Simulated time (minutes)",
        yaxis_title="Counts per minute (CPM)",
        hovermode="x unified",
        margin=dict(t=65, b=45),
    )

    fig_rad.update_xaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    fig_rad.update_yaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    st.plotly_chart(
        fig_rad,
        width="stretch",
        key="radiation_plot"
    )

    # --------------------------------------------------------
    # ENVIRONMENTAL MONITORING
    # --------------------------------------------------------
    st.header("Environmental Monitoring")

    fig_env = go.Figure()

    fig_env.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.temperature_history),
        mode="lines",
        line=dict(color="rgba(251,146,60,0.18)", width=10),
        hoverinfo="skip",
        showlegend=False
    ))

    fig_env.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.temperature_history),
        name="Temperature (°C)",
        line=dict(color="#fb923c", width=2.5)
    ))

    fig_env.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.humidity_history),
        mode="lines",
        line=dict(color="rgba(56,189,248,0.18)", width=10),
        hoverinfo="skip",
        showlegend=False
    ))

    fig_env.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.humidity_history),
        name="Humidity (%)",
        line=dict(color="#38bdf8", width=2.5)
    ))

    fig_env.update_layout(
        template="plotly_dark",
        height=360,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Agency FB, Arial Narrow",
            color="#ffffff",
            size=15
        ),
        xaxis_title="Simulated time (minutes)",
        yaxis_title="Sensor reading",
        hovermode="x unified",
    )

    fig_env.update_xaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    fig_env.update_yaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    st.plotly_chart(
        fig_env,
        width="stretch",
        key="environment_plot"
    )

    # --------------------------------------------------------
    # SOLAR POWER MONITORING
    # --------------------------------------------------------
    st.header("Solar Power Monitoring")

    fig_battery = go.Figure()

    fig_battery.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.battery_history),
        mode="lines",
        line=dict(color="rgba(250,204,21,0.20)", width=11),
        hoverinfo="skip",
        showlegend=False
    ))

    fig_battery.add_trace(go.Scatter(
        x=list(system.time_history),
        y=list(system.battery_history),
        name="Battery voltage",
        fill="tozeroy",
        fillcolor="rgba(250,204,21,0.08)",
        line=dict(color="#facc15", width=2.5)
    ))

    fig_battery.add_hline(
        y=LOW_BATTERY,
        line_dash="dash",
        line_color="#fb923c",
        annotation_text="Low battery"
    )

    fig_battery.add_hline(
        y=CRITICAL_BATTERY,
        line_dash="dot",
        line_color="#ef4444",
        annotation_text="Critical battery"
    )

    fig_battery.update_layout(
        template="plotly_dark",
        height=340,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Agency FB, Arial Narrow",
            color="#ffffff",
            size=15
        ),
        xaxis_title="Simulated time (minutes)",
        yaxis_title="Battery voltage (V)",
    )

    fig_battery.update_xaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    fig_battery.update_yaxes(
        gridcolor="rgba(255,255,255,0.20)",
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff")
    )

    st.plotly_chart(
        fig_battery,
        width="stretch",
        key="battery_plot"
    )

    # --------------------------------------------------------
    # SYSTEM ACTIVITY LOG
    # --------------------------------------------------------
    st.header("System Activity Log")

    if system.event_log:

        for event in reversed(system.event_log):

            st.text(event)

    else:

        st.info("No system events have been recorded.")

    # --------------------------------------------------------
    # RECORDED SIMULATION DATA
    # --------------------------------------------------------
    st.header("Recorded Simulation Data")

    if system.records:

        output_df = pd.DataFrame(system.records)

        st.dataframe(
            output_df.tail(10),
            width="stretch"
        )

        csv_data = output_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Simulation CSV",
            data=csv_data,
            file_name="radiation_simulation_log.csv",
            mime="text/csv",
            key="download_simulation_csv",
        )

    else:

        st.info("Start the simulation to generate data.")


live_dashboard()


# ============================================================
# 8. SCIENTIFIC SCOPE AND LIMITATIONS
# ============================================================
with st.expander("Scientific Scope and Limitations"):

    st.write("""
    1. This is a computer simulation, not an actual ESP32 hardware feed.
    2. CPM represents detector pulse counts per minute.
    3. A conventional Geiger-Müller detector cannot identify U-238, Ra-226,
       Th-232 and K-40 separately.
    4. Isotope-specific soil activity concentrations in Bq/kg require
       laboratory analysis, such as HPGe gamma-ray spectroscopy.
    5. Radiation source profiles, battery behavior and environmental sensor
       changes are illustrative assumptions.
    6. The background image is decorative and its displayed graphics or
       numbers are not measurement data from the simulation.
    """)

st.caption(
    "Academic demonstration | Nuclear Engineering and Space Science Engineering"
)
