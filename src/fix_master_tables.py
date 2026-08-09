import sqlite3
import pandas as pd
from pathlib import Path

DB_PATH = "db/nifty100.db"
RAW = Path("data/raw")

def main():

    print("=" * 60)
    print("REBUILDING MASTER TABLES")
    print("=" * 60)

    conn = sqlite3.connect(DB_PATH)

    # ---------------------------------------------------------
    # 1. SECTORS
    # ---------------------------------------------------------
    print("\nLoading sectors.xlsx...")

    sectors = pd.read_excel(RAW / "sectors.xlsx")

    sectors.columns = [
        str(c).strip().lower().replace(" ", "_")
        for c in sectors.columns
    ]

    sectors.to_sql(
        "sectors",
        conn,
        if_exists="replace",
        index=False
    )

    print(f"Sectors loaded: {len(sectors)}")
    print(f"Unique companies: {sectors['company_id'].nunique()}")

    # ---------------------------------------------------------
    # 2. MARKET CAP
    # ---------------------------------------------------------
    print("\nLoading market_cap.xlsx...")

    market_cap = pd.read_excel(RAW / "market_cap.xlsx")

    market_cap.columns = [
        str(c).strip().lower().replace(" ", "_")
        for c in market_cap.columns
    ]

    market_cap.to_sql(
        "market_cap",
        conn,
        if_exists="replace",
        index=False
    )

    print(f"Market cap rows: {len(market_cap)}")
    print(
        f"Market cap companies: "
        f"{market_cap['company_id'].nunique()}"
    )

    # ---------------------------------------------------------
    # 3. STOCK PRICES
    # ---------------------------------------------------------
    print("\nLoading stock_prices.xlsx...")

    stock_prices = pd.read_excel(RAW / "stock_prices.xlsx")

    stock_prices.columns = [
        str(c).strip().lower().replace(" ", "_")
        for c in stock_prices.columns
    ]

    stock_prices.to_sql(
        "stock_prices",
        conn,
        if_exists="replace",
        index=False
    )

    print(f"Stock price rows: {len(stock_prices)}")
    print(
        f"Stock price companies: "
        f"{stock_prices['company_id'].nunique()}"
    )

    # ---------------------------------------------------------
    # 4. PEER GROUPS
    # ---------------------------------------------------------
    print("\nLoading peer_groups.xlsx...")

    peers = pd.read_excel(RAW / "peer_groups.xlsx")

    peers.columns = [
        str(c).strip().lower().replace(" ", "_")
        for c in peers.columns
    ]

    peers.to_sql(
        "peer_groups",
        conn,
        if_exists="replace",
        index=False
    )

    print(f"Peer rows: {len(peers)}")
    print(
        f"Peer groups: "
        f"{peers['peer_group_name'].nunique()}"
    )
    print(
        f"Companies with peer assignments: "
        f"{peers['company_id'].nunique()}"
    )

    # ---------------------------------------------------------
    # 5. REBUILD COMPANIES MASTER TABLE
    # ---------------------------------------------------------
    print("\nRebuilding companies table from sectors...")

    companies = sectors[["company_id"]].drop_duplicates().copy()

    companies["company_name"] = companies["company_id"]
    companies["ticker"] = companies["company_id"]

    companies = companies[
        ["company_id", "company_name", "ticker"]
    ]

    companies.to_sql(
        "companies",
        conn,
        if_exists="replace",
        index=False
    )

    print(f"Companies loaded: {len(companies)}")

    # ---------------------------------------------------------
    # 6. VALIDATION
    # ---------------------------------------------------------
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)

    tables = [
        "companies",
        "sectors",
        "market_cap",
        "stock_prices",
        "peer_groups",
        "profit_loss_raw",
        "cash_flow_raw",
        "financial_ratios",
    ]

    for table in tables:

        try:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table:20} : {count}")

        except Exception as e:

            print(f"{table:20} : ERROR - {e}")

    # ---------------------------------------------------------
    # 7. COMPANY COUNTS
    # ---------------------------------------------------------

    print("\nDistinct company counts:")

    for table in [
        "companies",
        "sectors",
        "market_cap",
        "stock_prices",
        "profit_loss_raw",
        "cash_flow_raw",
        "financial_ratios",
    ]:

        try:

            count = conn.execute(
                f"SELECT COUNT(DISTINCT company_id) "
                f"FROM {table}"
            ).fetchone()[0]

            print(f"{table:20} : {count}")

        except Exception:
            pass

    conn.commit()
    conn.close()

    print("\nMaster tables rebuilt successfully!")


if __name__ == "__main__":
    main()