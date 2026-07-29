import streamlit as st

st.set_page_config(
    page_title="Nifty 100 Analytics",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 Nifty 100 Analytics Dashboard")

st.write(
    """
Welcome!

Use the sidebar to navigate through the dashboard.

Available Screens

• Home
• Company Profile
• Screener
• Peer Comparison
• Trend Analysis
• Sector Analysis
• Capital Allocation
• Annual Reports
"""
)

st.success("Dashboard Loaded Successfully ✅")