import sqlite3
import pandas as pd

DB = "db/nifty100.db"

# Read Excel
df = pd.read_excel("data/raw/documents.xlsx", header=1)

# Clean column names
df.columns = [str(c).strip() for c in df.columns]

conn = sqlite3.connect(DB)

df.to_sql(
    "documents_raw",
    conn,
    if_exists="replace",
    index=False
)

conn.close()

print("documents_raw loaded successfully!")
print("Rows:", len(df))