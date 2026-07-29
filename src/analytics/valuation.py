import sqlite3
import pandas as pd

DB = "db/nifty100.db"

conn = sqlite3.connect(DB)

market = pd.read_sql(
    "SELECT * FROM market_cap",
    conn
)

ratios = pd.read_sql(
    "SELECT * FROM financial_ratios",
    conn
)

conn.close()

# ---------------- Merge ----------------

df = market.merge(
    ratios,
    on=["company_id", "year"],
    how="left"
)

# ---------------- FCF Yield ----------------

df["fcf_yield_pct"] = (
    df["free_cash_flow_cr"] /
    df["market_cap_crore"]
) * 100

# ---------------- Sector Median PE ----------------

sector_pe = (
    df.groupby("company_id")["pe_ratio"]
    .median()
    .reset_index(name="median_pe")
)

df = df.merge(
    sector_pe,
    on="company_id",
    how="left"
)

# ---------------- Flag ----------------

def label(row):

    if pd.isna(row["pe_ratio"]):
        return "N/A"

    if row["pe_ratio"] > row["median_pe"] * 1.5:
        return "Caution"

    if row["pe_ratio"] < row["median_pe"] * 0.7:
        return "Discount"

    return "Fair"

df["flag"] = df.apply(label, axis=1)

# ---------------- Export ----------------

cols = [
    "company_id",
    "year",
    "market_cap_crore",
    "pe_ratio",
    "pb_ratio",
    "ev_ebitda",
    "fcf_yield_pct",
    "flag"
]

df[cols].to_excel(
    "output/valuation_summary.xlsx",
    index=False
)

df[
    df.flag != "Fair"
][cols].to_csv(
    "output/valuation_flags.csv",
    index=False
)

print("Valuation Completed")