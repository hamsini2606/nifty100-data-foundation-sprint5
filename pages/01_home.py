import streamlit as st
import plotly.express as px
from src.dashboard.utils.db import *

st.title("🏠 Home Dashboard")

companies = get_companies()
ratios = get_ratios()
market = get_market()
sectors = get_sectors()

# ---------------- KPI CARDS ----------------

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Companies",
    len(companies)
)

if "net_profit_margin_pct" in ratios.columns:
    c2.metric(
        "Avg NPM",
        round(ratios["net_profit_margin_pct"].mean(),2)
    )

if "operating_profit_margin_pct" in ratios.columns:
    c3.metric(
        "Avg OPM",
        round(ratios["operating_profit_margin_pct"].mean(),2)
    )

if "pe_ratio" in market.columns:
    c4.metric(
        "Median PE",
        round(market["pe_ratio"].median(),2)
    )

st.divider()

# ---------------- SECTOR PIE ----------------

st.subheader("Sector Distribution")

sector_count = (
    sectors.groupby("broad_sector")
    .size()
    .reset_index(name="Companies")
)

fig = px.pie(
    sector_count,
    names="broad_sector",
    values="Companies",
    hole=0.5,
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.divider()

# ---------------- MARKET CAP ----------------

st.subheader("Top Market Cap Companies")

if "market_cap_crore" in market.columns:

    top = market.sort_values(
        "market_cap_crore",
        ascending=False
    ).head(10)

    st.dataframe(
        top,
        use_container_width=True
    )

st.divider()

# ---------------- FINANCIAL RATIOS ----------------

st.subheader("Financial Ratios")

st.dataframe(
    ratios.head(20),
    use_container_width=True
)
st.metric("🏢 Companies", len(companies))
st.metric("📈 Avg P/E", round(market["pe_ratio"].mean(), 2))
st.metric("💰 Avg P/B", round(market["pb_ratio"].mean(), 2))
st.metric("📊 Avg ROE", round(ratios["return_on_equity_pct"].mean(), 2))