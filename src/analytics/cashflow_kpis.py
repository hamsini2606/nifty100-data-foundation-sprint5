import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd


DB_PATH = Path("db/nifty100.db")
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

EXCEL_OUTPUT = OUTPUT_DIR / "cashflow_intelligence.xlsx"
DISTRESS_OUTPUT = OUTPUT_DIR / "distress_alerts.csv"


def get_connection():
    return sqlite3.connect(DB_PATH)


def load_data():
    print("\n==============================")
    print("   CASH FLOW INTELLIGENCE")
    print("==============================")

    conn = get_connection()

    print("\nLoading database...")

    companies = pd.read_sql(
        """
        SELECT company_id
        FROM companies
        """,
        conn,
    )

    sectors = pd.read_sql(
        """
        SELECT company_id,
               broad_sector,
               sub_sector,
               index_weight_pct,
               market_cap_category
        FROM sectors
        """,
        conn,
    )

    cashflow = pd.read_sql(
        """
        SELECT *
        FROM cash_flow_raw
        """,
        conn,
    )

    pnl = pd.read_sql(
        """
        SELECT *
        FROM profit_loss_raw
        """,
        conn,
    )

    print("Cash Flow rows:", len(cashflow))
    print("P&L rows:", len(pnl))
    print("Companies:", companies["company_id"].nunique())
    print("Sectors:", sectors["company_id"].nunique())

    conn.close()

    # ---------------------------------------------------------
    # MASTER UNIVERSE = 92 COMPANIES
    # ---------------------------------------------------------

    universe = set(companies["company_id"].dropna().astype(str))

    cashflow["company_id"] = cashflow["company_id"].astype(str)
    pnl["company_id"] = pnl["company_id"].astype(str)
    sectors["company_id"] = sectors["company_id"].astype(str)

    # Keep ONLY companies belonging to the master 92-company universe
    cashflow = cashflow[
        cashflow["company_id"].isin(universe)
    ].copy()

    pnl = pnl[
        pnl["company_id"].isin(universe)
    ].copy()

    sectors = sectors[
        sectors["company_id"].isin(universe)
    ].copy()

    print("\nAfter master-universe filtering:")
    print("Cash Flow companies:", cashflow["company_id"].nunique())
    print("P&L companies:", pnl["company_id"].nunique())
    print("Sector companies:", sectors["company_id"].nunique())

    return companies, sectors, cashflow, pnl


def find_column(df, candidates):
    """
    Find the first matching column from candidates.
    """

    normalized = {
        str(col).strip().lower().replace(" ", "_"): col
        for col in df.columns
    }

    for candidate in candidates:
        key = candidate.lower().replace(" ", "_")

        if key in normalized:
            return normalized[key]

    return None


def prepare_cashflow_columns(df):
    """
    Normalize common cash-flow column names.
    """

    rename_map = {}

    mapping = {
        "year": ["year", "Year"],
        "operating_activity": [
            "operating_activity",
            "operating_cash_flow",
            "cfo",
            "cash_from_operations_cr",
        ],
        "investing_activity": [
            "investing_activity",
            "cash_from_investing",
            "cfi",
        ],
        "financing_activity": [
            "financing_activity",
            "cash_from_financing",
            "cff",
        ],
        "net_cash_flow": [
            "net_cash_flow",
            "net_cashflow",
        ],
    }

    for target, candidates in mapping.items():

        found = find_column(df, candidates)

        if found is not None:
            rename_map[found] = target

    df = df.rename(columns=rename_map)

    required = [
        "company_id",
        "year",
        "operating_activity",
        "investing_activity",
        "financing_activity",
    ]

    for col in required:
        if col not in df.columns:
            df[col] = np.nan

    return df


def prepare_pnl_columns(df):

    rename_map = {}

    mapping = {
        "year": ["year", "Year"],
        "sales": ["sales", "revenue"],
        "net_profit": [
            "net_profit",
            "netprofit",
            "profit_after_tax",
            "pat",
        ],
    }

    for target, candidates in mapping.items():

        found = find_column(df, candidates)

        if found is not None:
            rename_map[found] = target

    df = df.rename(columns=rename_map)

    for col in ["year", "sales", "net_profit"]:
        if col not in df.columns:
            df[col] = np.nan

    return df


def safe_cagr(start, end, years):

    try:

        start = float(start)
        end = float(end)

        if start <= 0 or end <= 0 or years <= 0:
            return np.nan

        return ((end / start) ** (1 / years) - 1) * 100

    except Exception:
        return np.nan


def classify_cfo_quality(score):

    if pd.isna(score):
        return "Unknown"

    if score > 1.0:
        return "High Quality"

    if score >= 0.5:
        return "Moderate"

    return "Accrual Risk"


def classify_capex(value):

    if pd.isna(value):
        return "Unknown"

    if value < 3:
        return "Asset Light"

    if value <= 8:
        return "Moderate"

    return "Capital Intensive"


def process_company(company_id, sector, cf_company, pnl_company):

    cf_company = cf_company.copy()
    pnl_company = pnl_company.copy()

    cf_company["year"] = pd.to_numeric(
        cf_company["year"],
        errors="coerce",
    )

    pnl_company["year"] = pd.to_numeric(
        pnl_company["year"],
        errors="coerce",
    )

    cf_company = cf_company.sort_values("year")
    pnl_company = pnl_company.sort_values("year")

    # ---------------------------------------------------------
    # Merge CFO with PAT
    # ---------------------------------------------------------

    merged = pd.merge(
        cf_company,
        pnl_company[
            [
                "year",
                "net_profit",
                "sales",
            ]
        ],
        on="year",
        how="left",
    )

    # ---------------------------------------------------------
    # CFO / PAT
    # ---------------------------------------------------------

    merged["cfo_pat_ratio"] = np.where(
        merged["net_profit"].abs() > 0,
        merged["operating_activity"] / merged["net_profit"].abs(),
        np.nan,
    )

    recent_5 = merged.tail(5)

    cfo_quality_score = recent_5["cfo_pat_ratio"].mean()

    cfo_quality_label = classify_cfo_quality(
        cfo_quality_score
    )

    # ---------------------------------------------------------
    # CapEx intensity
    # ---------------------------------------------------------

    latest = merged.iloc[-1] if len(merged) else None

    if latest is not None:

        sales = latest.get("sales", np.nan)

        if pd.notna(sales) and sales != 0:

            capex_intensity = (
                abs(latest["investing_activity"])
                / abs(sales)
                * 100
            )

        else:
            capex_intensity = np.nan

    else:
        capex_intensity = np.nan

    capex_label = classify_capex(
        capex_intensity
    )

    # ---------------------------------------------------------
    # FCF
    # ---------------------------------------------------------

    merged["fcf"] = (
        merged["operating_activity"]
        + merged["investing_activity"]
    )

    fcf_cagr = np.nan

    if len(merged) >= 6:

        start_fcf = merged.iloc[-6]["fcf"]
        end_fcf = merged.iloc[-1]["fcf"]

        fcf_cagr = safe_cagr(
            abs(start_fcf),
            abs(end_fcf),
            5,
        )

    # ---------------------------------------------------------
    # FCF conversion
    # ---------------------------------------------------------

    if latest is not None:

        pat = latest.get("net_profit", np.nan)
        fcf = latest.get("fcf", np.nan)

        if pd.notna(pat) and pat != 0:

            fcf_conversion = (
                fcf / abs(pat)
            ) * 100

        else:

            fcf_conversion = np.nan

    else:

        fcf_conversion = np.nan

    # ---------------------------------------------------------
    # Distress signal
    #
    # CFO < 0 AND CFF > 0
    # ---------------------------------------------------------

    distress_flag = False

    if latest is not None:

        cfo = latest["operating_activity"]
        cff = latest["financing_activity"]

        if (
            pd.notna(cfo)
            and pd.notna(cff)
            and cfo < 0
            and cff > 0
        ):
            distress_flag = True

    # ---------------------------------------------------------
    # Deleveraging
    #
    # CFF < 0 is used as repayment signal.
    # ---------------------------------------------------------

    deleveraging_flag = False

    if len(merged) >= 2:

        previous_cff = merged.iloc[-2][
            "financing_activity"
        ]

        current_cff = merged.iloc[-1][
            "financing_activity"
        ]

        if (
            pd.notna(previous_cff)
            and pd.notna(current_cff)
            and current_cff < 0
            and current_cff < previous_cff
        ):
            deleveraging_flag = True

    # ---------------------------------------------------------
    # Capital allocation classification
    # ---------------------------------------------------------

    if distress_flag:

        capital_allocation = "Distress Signal"

    elif deleveraging_flag:

        capital_allocation = "Deleveraging"

    elif (
        pd.notna(fcf_conversion)
        and fcf_conversion > 100
    ):

        capital_allocation = "Cash Generator"

    elif (
        pd.notna(capex_intensity)
        and capex_intensity > 8
    ):

        capital_allocation = "Reinvestor"

    elif (
        pd.notna(fcf_conversion)
        and fcf_conversion > 0
    ):

        capital_allocation = "Shareholder Return"

    else:

        capital_allocation = "Capital Consumer"

    return {
        "company_id": company_id,
        "sector": sector,
        "cfo_quality_score": cfo_quality_score,
        "cfo_quality_label": cfo_quality_label,
        "capex_intensity_pct": capex_intensity,
        "capex_label": capex_label,
        "fcf_cagr_5yr": fcf_cagr,
        "fcf_conversion_pct": fcf_conversion,
        "distress_flag": distress_flag,
        "deleveraging_flag": deleveraging_flag,
        "capital_allocation_label": capital_allocation,
        "latest_cfo": (
            latest["operating_activity"]
            if latest is not None
            else np.nan
        ),
        "latest_cff": (
            latest["financing_activity"]
            if latest is not None
            else np.nan
        ),
        "latest_net_profit": (
            latest["net_profit"]
            if latest is not None
            else np.nan
        ),
    }


def process_cashflow():

    companies, sectors, cashflow, pnl = load_data()

    cashflow = prepare_cashflow_columns(
        cashflow
    )

    pnl = prepare_pnl_columns(
        pnl
    )

    # ---------------------------------------------------------
    # Sector lookup
    # ---------------------------------------------------------

    sector_lookup = (
        sectors
        .drop_duplicates("company_id")
        .set_index("company_id")["broad_sector"]
        .to_dict()
    )

    results = []

    # IMPORTANT:
    # Iterate through MASTER companies only.
    # This guarantees exactly 92 rows.
    # ---------------------------------------------------------

    master_companies = sorted(
        companies["company_id"]
        .dropna()
        .astype(str)
        .unique()
    )

    print(
        "\nMaster company universe:",
        len(master_companies),
    )

    for company_id in master_companies:

        cf_company = cashflow[
            cashflow["company_id"] == company_id
        ]

        pnl_company = pnl[
            pnl["company_id"] == company_id
        ]

        sector = sector_lookup.get(
            company_id,
            "Unknown",
        )

        result = process_company(
            company_id,
            sector,
            cf_company,
            pnl_company,
        )

        results.append(result)

    output = pd.DataFrame(results)

    # ---------------------------------------------------------
    # FINAL SAFETY CHECK
    # ---------------------------------------------------------

    output = output[
        output["company_id"].isin(master_companies)
    ].copy()

    output = (
        output
        .drop_duplicates("company_id")
        .sort_values("company_id")
        .reset_index(drop=True)
    )

    print(
        "\nCompanies in output:",
        output["company_id"].nunique(),
    )

    print(
        "Output rows:",
        len(output),
    )

    # ---------------------------------------------------------
    # Excel output
    # ---------------------------------------------------------

    excel_columns = [
        "company_id",
        "sector",
        "cfo_quality_score",
        "cfo_quality_label",
        "capex_intensity_pct",
        "capex_label",
        "fcf_cagr_5yr",
        "fcf_conversion_pct",
        "distress_flag",
        "deleveraging_flag",
        "capital_allocation_label",
    ]

    output[
        excel_columns
    ].to_excel(
        EXCEL_OUTPUT,
        index=False,
    )

    # ---------------------------------------------------------
    # Distress alerts
    # ---------------------------------------------------------

    distress = output[
        output["distress_flag"] == True
    ][
        [
            "company_id",
            "latest_cfo",
            "latest_cff",
            "latest_net_profit",
        ]
    ].copy()

    distress.columns = [
        "company_id",
        "CFO",
        "CFF",
        "latest_net_profit",
    ]

    distress.to_csv(
        DISTRESS_OUTPUT,
        index=False,
    )

    # ---------------------------------------------------------
    # Console summary
    # ---------------------------------------------------------

    print(
        "\nDistress companies:",
        len(distress),
    )

    print("\nCFO QUALITY DISTRIBUTION:")

    print(
        output["cfo_quality_label"]
        .value_counts()
        .to_string()
    )

    print("\nCAPEX DISTRIBUTION:")

    print(
        output["capex_label"]
        .value_counts()
        .to_string()
    )

    print("\nCAPITAL ALLOCATION DISTRIBUTION:")

    print(
        output["capital_allocation_label"]
        .value_counts()
        .to_string()
    )

    print("\nOUTPUT FILES:")
    print(EXCEL_OUTPUT)
    print(DISTRESS_OUTPUT)

    print("\nDone!")

    return output


if __name__ == "__main__":
    process_cashflow()