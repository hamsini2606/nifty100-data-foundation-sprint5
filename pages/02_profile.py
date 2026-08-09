import streamlit as st
import plotly.express as px

from src.dashboard.utils.db import (
    get_companies,
    get_profit,
    get_cashflow,
    get_sectors,
    load,
)

st.title("🏢 Company Profile")

companies = get_companies()
profit = get_profit()
cashflow = get_cashflow()
sectors = get_sectors()

ticker = st.selectbox(
    "Select Company",
    sorted(companies["company_id"].unique())
)

# ---------------- COMPANY INFO ----------------

sector = sectors[sectors.company_id == ticker]

st.subheader(ticker)

if not sector.empty:

    col1, col2 = st.columns(2)

    col1.write("**Sector**")
    col1.write(sector.iloc[0]["broad_sector"])

    col2.write("**Sub Sector**")
    col2.write(sector.iloc[0]["sub_sector"])

st.divider()

# ---------------- PROFIT DATA ----------------

pl = profit[profit.company_id == ticker]

if pl.empty:

    st.warning("No Profit & Loss data available")

    st.stop()

# Remove TTM
pl = pl[pl["year"] != "TTM"]

# ---------------- KPI CARDS ----------------

latest = pl.iloc[-1]

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Sales",
    latest["sales"]
)

c2.metric(
    "Net Profit",
    latest["net_profit"]
)

c3.metric(
    "Operating Margin",
    latest["opm_percentage"]
)

c4.metric(
    "EPS",
    latest["eps"]
)

st.divider()

# ---------------- Revenue Chart ----------------

st.subheader("Revenue Trend")

fig = px.bar(
    pl,
    x="year",
    y="sales"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# ---------------- Profit Chart ----------------

st.subheader("Net Profit Trend")

fig = px.line(
    pl,
    x="year",
    y="net_profit",
    markers=True
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# ---------------- Cash Flow ----------------

cf = cashflow[cashflow.company_id == ticker]

if not cf.empty:

    st.subheader("Operating Cash Flow")

    fig = px.line(
        cf,
        x="year",
        y="operating_activity",
        markers=True
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )
    pros = load("pros_cons_raw")

pc = pros[pros["company_id"] == ticker]

if not pc.empty:
    st.success("Pros")
    st.write(pc.iloc[0]["pros"])

    st.error("Cons")
    st.write(pc.iloc[0]["cons"])