import sqlite3
import pandas as pd

DB = "db/nifty100.db"

conn = sqlite3.connect(DB)


def load_excel(file_name, table_name):
    print(f"\nLoading {file_name}...")

    path = f"data/raw/{file_name}"

    # Read second row as header
    df = pd.read_excel(path, header=1)

    # Clean column names
    df.columns = [str(c).strip() for c in df.columns]

    # Store in SQLite
    df.to_sql(
        table_name,
        conn,
        if_exists="replace",
        index=False
    )

    print(f"{table_name} -> {len(df)} rows")


load_excel("documents.xlsx", "documents_raw")
load_excel("prosandcons .xlsx", "pros_cons_raw")
load_excel("balancesheet .xlsx", "balance_sheet_raw")
load_excel("analysis .xlsx", "analysis_raw")

conn.close()

print("\nAll remaining tables loaded successfully!")