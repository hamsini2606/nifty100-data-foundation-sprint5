import os
import sqlite3
import pandas as pd

from tearsheet import generate_tearsheet


DB_PATH = "db/nifty100.db"
OUTPUT_DIR = "reports/tearsheets"
SKIPPED_FILE = "output/skipped_tearsheets.csv"


def get_company_universe():
    """Get the official 92-company universe from sectors table."""

    conn = sqlite3.connect(DB_PATH)

    df = pd.read_sql(
        """
        SELECT DISTINCT company_id
        FROM sectors
        ORDER BY company_id
        """,
        conn
    )

    conn.close()

    return df["company_id"].dropna().tolist()


def get_year_count(ticker):
    """Count available financial years for a company."""

    conn = sqlite3.connect(DB_PATH)

    # Use financial ratios as the primary year coverage table
    try:
        df = pd.read_sql(
            """
            SELECT DISTINCT year
            FROM financial_ratios
            WHERE company_id = ?
            """,
            conn,
            params=(ticker,)
        )
    except Exception:
        df = pd.DataFrame()

    conn.close()

    return len(df)


def main():

    print("=" * 60)
    print("BATCH TEARSHEET GENERATION")
    print("=" * 60)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs("output", exist_ok=True)

    companies = get_company_universe()

    print(f"\nMaster company universe: {len(companies)}")
    print("Target: 92 companies\n")

    generated = []
    skipped = []
    failed = []

    for number, ticker in enumerate(companies, start=1):

        print("-" * 60)
        print(f"[{number}/{len(companies)}] Processing: {ticker}")

        try:
            year_count = get_year_count(ticker)

            print(f"Available years: {year_count}")

            # Requirement: skip companies with fewer than 3 years
            if year_count < 3:

                print(f"SKIPPED: {ticker} - fewer than 3 years of data")

                skipped.append({
                    "company_id": ticker,
                    "years_available": year_count,
                    "reason": "Fewer than 3 years of data"
                })

                continue

            # Generate tearsheet
            output_file = generate_tearsheet(ticker)

            if output_file and os.path.exists(output_file):

                size_kb = os.path.getsize(output_file) / 1024

                print(
                    f"GENERATED: {ticker} "
                    f"({size_kb:.1f} KB)"
                )

                generated.append({
                    "company_id": ticker,
                    "file": output_file,
                    "size_kb": round(size_kb, 2)
                })

            else:

                print(f"FAILED: PDF not created for {ticker}")

                failed.append({
                    "company_id": ticker,
                    "reason": "PDF file was not created"
                })

        except Exception as e:

            print(f"ERROR: {ticker}")
            print(f"Reason: {e}")

            failed.append({
                "company_id": ticker,
                "reason": str(e)
            })

    # ---------------------------------------------------------
    # Save skipped companies
    # ---------------------------------------------------------

    skipped_df = pd.DataFrame(skipped)

    if len(skipped_df) > 0:
        skipped_df.to_csv(
            SKIPPED_FILE,
            index=False
        )
    else:
        pd.DataFrame(
            columns=[
                "company_id",
                "years_available",
                "reason"
            ]
        ).to_csv(
            SKIPPED_FILE,
            index=False
        )

    # ---------------------------------------------------------
    # Save failed companies
    # ---------------------------------------------------------

    failed_file = "output/failed_tearsheets.csv"

    pd.DataFrame(
        failed
    ).to_csv(
        failed_file,
        index=False
    )

    # ---------------------------------------------------------
    # Final summary
    # ---------------------------------------------------------

    print("\n")
    print("=" * 60)
    print("BATCH GENERATION COMPLETE")
    print("=" * 60)

    print(f"Master companies : {len(companies)}")
    print(f"Generated        : {len(generated)}")
    print(f"Skipped          : {len(skipped)}")
    print(f"Failed           : {len(failed)}")

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nSkipped file:")
    print(SKIPPED_FILE)

    print("\nFailed file:")
    print(failed_file)

    print("=" * 60)


if __name__ == "__main__":
    main()