import streamlit as st

from src.dashboard.utils.db import load

st.title("📄 Annual Reports")

docs = load("documents_raw")

companies = sorted(
    docs["company_id"].dropna().unique()
)

ticker = st.selectbox(
    "Company",
    companies
)

df = docs[
    docs["company_id"] == ticker
]

if df.empty:

    st.warning("No reports available.")

else:

    st.dataframe(df)

    for _, row in df.iterrows():

        st.markdown(
            f"**{row['Year']}** → {row['Annual_Report']}"
        )