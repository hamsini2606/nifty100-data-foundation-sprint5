import streamlit as st
import plotly.express as px

from src.dashboard.utils.db import get_market

st.title("💰 Capital Allocation")

market = get_market()

fig = px.treemap(
    market,
    path=["company_id"],
    values="market_cap_crore"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    market,
    use_container_width=True
)
for _, row in df.iterrows():
    st.markdown(
        f"[📄 {row['Year']} Annual Report]({row['Annual_Report']})"
    )