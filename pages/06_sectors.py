import streamlit as st
import plotly.express as px

from src.dashboard.utils.db import (
    get_sectors,
    get_market,
)

st.title("🏭 Sector Analysis")

sector = get_sectors()
market = get_market()

merged = sector.merge(
    market,
    on="company_id",
    how="left"
)

sectors = sorted(
    merged["broad_sector"].dropna().unique()
)

selected = st.selectbox(
    "Sector",
    sectors
)

df = merged[
    merged["broad_sector"] == selected
]

if "market_cap_crore" in df.columns:

    fig = px.scatter(
        df,
        x="market_cap_crore",
        y="pe_ratio",
        size="market_cap_crore",
        hover_name="company_id"
    )

    st.plotly_chart(fig, use_container_width=True)

st.dataframe(df)
fig = px.bar(
    merged.groupby("broad_sector")["pe_ratio"]
    .mean()
    .reset_index(),
    x="broad_sector",
    y="pe_ratio"
)

st.plotly_chart(fig)