import streamlit as st
import pandas as pd

from src.dashboard.utils.db import get_ratios
from src.screener.engine import ScreenerEngine

st.title("🔍 Financial Screener")

engine = ScreenerEngine()

df = get_ratios()

st.sidebar.header("Filters")

roe = st.sidebar.slider(
    "Net Profit Margin (%)",
    0.0,
    50.0,
    5.0
)

opm = st.sidebar.slider(
    "Operating Margin (%)",
    0.0,
    50.0,
    10.0
)

fcf = st.sidebar.slider(
    "Free Cash Flow",
    -10000.0,
    100000.0,
    0.0
)

st.sidebar.divider()

preset = st.sidebar.selectbox(
    "Preset",
    [
        "Custom",
        "Quality",
        "Growth",
        "Dividend"
    ]
)

filtered = df.copy()

filtered = filtered[
    filtered["net_profit_margin_pct"] >= roe
]

filtered = filtered[
    filtered["operating_profit_margin_pct"] >= opm
]

filtered = filtered[
    filtered["free_cash_flow_cr"] >= fcf
]

st.metric(
    "Companies Found",
    len(filtered)
)

st.dataframe(
    filtered,
    use_container_width=True
)

csv = filtered.to_csv(index=False)

st.download_button(
    "📥 Download CSV",
    csv,
    "screener_results.csv",
    "text/csv"
)

st.download_button(
    "Download CSV",
    csv,
    "screener.csv",
    "text/csv"
)
