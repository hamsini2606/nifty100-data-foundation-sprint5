import sqlite3
import pandas as pd
import streamlit as st

DB = "db/nifty100.db"


@st.cache_data
def load(table):
    conn = sqlite3.connect(DB)
    df = pd.read_sql(f"SELECT * FROM {table}", conn)
    conn.close()
    return df


def get_companies():
    return load("companies")


def get_ratios():
    return load("financial_ratios")


def get_market():
    return load("market_cap")


def get_sectors():
    return load("sectors")


def get_peers():
    return load("peer_groups")


def get_profit():
    return load("profit_loss_raw")


def get_cashflow():
    return load("cash_flow_raw")