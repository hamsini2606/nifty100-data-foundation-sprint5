import streamlit as st
import plotly.express as px

from src.dashboard.utils.db import get_profit

st.title("📈 Trend Analysis")

profit = get_profit()

companies = sorted(profit["company_id"].dropna().unique())

ticker = st.selectbox("Select Company", companies)

metrics = [
    "sales",
    "operating_profit",
    "profit_before_tax",
    "net_profit",
    "eps",
]

selected = st.multiselect(
    "Select up to 3 metrics",
    metrics,
    default=["sales"]
)

df = profit[
    (profit["company_id"] == ticker) &
    (profit["year"] != "TTM")
]

if len(selected):

    fig = px.line(
        df,
        x="year",
        y=selected,
        markers=True
    )

    st.plotly_chart(fig, use_container_width=True)
    df["YoY %"] = df["sales"].pct_change() * 100

st.dataframe(df[["year", "sales", "YoY %"]])