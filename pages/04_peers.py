import streamlit as st
import plotly.graph_objects as go
import pandas as pd

from src.dashboard.utils.db import (
    get_peers,
    get_ratios,
)

st.title("👥 Peer Comparison")

peers = get_peers()
ratios = get_ratios()

peer_groups = sorted(peers["peer_group_name"].dropna().unique())

group = st.selectbox(
    "Select Peer Group",
    peer_groups
)

group_df = peers[
    peers["peer_group_name"] == group
]

companies = sorted(
    group_df["company_id"].unique()
)

company = st.selectbox(
    "Select Company",
    companies
)

company_df = ratios[
    ratios["company_id"] == company
]

peer_ratio = ratios[
    ratios["company_id"].isin(companies)
]

if company_df.empty:

    st.warning("No financial ratios found.")

    st.stop()

latest = company_df.iloc[-1]

metrics = [
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "debt_to_equity",
    "interest_coverage",
    "asset_turnover",
]

company_values = []

peer_values = []

for metric in metrics:

    company_values.append(
        latest.get(metric,0)
    )

    peer_values.append(
        peer_ratio[metric].mean()
    )

fig = go.Figure()

fig.add_trace(
    go.Scatterpolar(
        r=company_values,
        theta=metrics,
        fill="toself",
        name=company
    )
)

fig.add_trace(
    go.Scatterpolar(
        r=peer_values,
        theta=metrics,
        name="Peer Average"
    )
)

fig.update_layout(
    polar=dict(radialaxis=dict(visible=True)),
    showlegend=True
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.subheader("Peer Companies")

table = peer_ratio.sort_values(
    "net_profit_margin_pct",
    ascending=False
)

st.dataframe(
    table,
    use_container_width=True
)
benchmark = peers[
    peers["is_benchmark"] == 1
]

st.subheader("Benchmark Company")

st.dataframe(benchmark)