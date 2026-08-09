import re
import sqlite3
import pandas as pd
from pathlib import Path


DB = "db/nifty100.db"
INPUT_FILE = "data/raw/analysis .xlsx"

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

PARSED_FILE = OUTPUT_DIR / "analysis_parsed.csv"
FAILURE_FILE = OUTPUT_DIR / "parse_failures.csv"


# ---------------------------------------------------------
# Regex
# ---------------------------------------------------------

PATTERN = re.compile(
    r"(\d+)\s*Years?:?\s*([\d.]+)\s*%",
    re.IGNORECASE
)


# ---------------------------------------------------------
# Read analysis Excel
# ---------------------------------------------------------

def load_analysis():

    df = pd.read_excel(
        INPUT_FILE,
        header=1
    )

    df.columns = [
        str(col).strip()
        for col in df.columns
    ]

    return df


# ---------------------------------------------------------
# Identify analysis columns
# ---------------------------------------------------------

def find_metric_columns(df):

    mapping = {}

    for column in df.columns:

        name = str(column).lower().replace(" ", "_")

        if "sales" in name and "growth" in name:
            mapping["compounded_sales_growth"] = column

        elif "profit" in name and "growth" in name:
            mapping["compounded_profit_growth"] = column

        elif "stock" in name and "cagr" in name:
            mapping["stock_price_cagr"] = column

        elif name == "roe" or "return_on_equity" in name:
            mapping["roe"] = column

    return mapping


# ---------------------------------------------------------
# Parse one text value
# ---------------------------------------------------------

def parse_value(value):

    if pd.isna(value):
        return None, None

    text = str(value).strip()

    match = PATTERN.search(text)

    if not match:
        return None, None

    period = int(match.group(1))
    percentage = float(match.group(2))

    return period, percentage


# ---------------------------------------------------------
# Main parser
# ---------------------------------------------------------

def main():

    print("Loading analysis.xlsx...")

    df = load_analysis()

    print("Columns:")
    print(df.columns.tolist())

    metric_columns = find_metric_columns(df)

    print("\nDetected metric columns:")
    print(metric_columns)

    parsed_rows = []
    failures = []

    for _, row in df.iterrows():

        company_id = row.get("company_id")

        if pd.isna(company_id):
            continue

        for metric_type, column in metric_columns.items():

            value = row.get(column)

            period, percentage = parse_value(value)

            if period is not None:

                parsed_rows.append({
                    "company_id": company_id,
                    "metric_type": metric_type,
                    "period_years": period,
                    "value_pct": percentage
                })

            elif not pd.isna(value):

                failures.append({
                    "company_id": company_id,
                    "metric_type": metric_type,
                    "raw_text": str(value)
                })


    parsed = pd.DataFrame(
        parsed_rows,
        columns=[
            "company_id",
            "metric_type",
            "period_years",
            "value_pct"
        ]
    )

    failures_df = pd.DataFrame(
        failures,
        columns=[
            "company_id",
            "metric_type",
            "raw_text"
        ]
    )


    parsed.to_csv(
        PARSED_FILE,
        index=False
    )

    failures_df.to_csv(
        FAILURE_FILE,
        index=False
    )


    print("\nParsing completed!")

    print(
        f"Parsed records: {len(parsed)}"
    )

    print(
        f"Failed records: {len(failures_df)}"
    )

    print(
        f"Saved: {PARSED_FILE}"
    )

    print(
        f"Saved: {FAILURE_FILE}"
    )


if __name__ == "__main__":
    main()