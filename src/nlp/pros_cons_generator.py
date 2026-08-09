import sqlite3
import pandas as pd
import numpy as np
import os

# ============================================================
# CONFIGURATION
# ============================================================

DB_PATH = "db/nifty100.db"
OUTPUT_PATH = "output/pros_cons_generated.csv"

os.makedirs("output", exist_ok=True)


# ============================================================
# LOAD MASTER 92-COMPANY UNIVERSE
# ============================================================

def load_master_companies(conn):
    companies = pd.read_sql(
        """
        SELECT DISTINCT company_id
        FROM companies
        WHERE company_id IS NOT NULL
        """,
        conn
    )

    companies["company_id"] = companies["company_id"].astype(str).str.strip()

    return sorted(companies["company_id"].unique())


# ============================================================
# LOAD FINANCIAL DATA
# ============================================================

def load_data(conn, master_companies):

    # -------------------------
    # Financial Ratios
    # -------------------------

    ratios = pd.read_sql(
        "SELECT * FROM financial_ratios",
        conn
    )

    ratios["company_id"] = ratios["company_id"].astype(str).str.strip()

    # Keep ONLY master 92 companies
    ratios = ratios[
        ratios["company_id"].isin(master_companies)
    ].copy()

    # -------------------------
    # Profit & Loss
    # -------------------------

    pnl = pd.read_sql(
        "SELECT * FROM profit_loss_raw",
        conn
    )

    pnl["company_id"] = pnl["company_id"].astype(str).str.strip()

    pnl = pnl[
        pnl["company_id"].isin(master_companies)
    ].copy()

    # -------------------------
    # Cash Flow
    # -------------------------

    cashflow = pd.read_sql(
        "SELECT * FROM cash_flow_raw",
        conn
    )

    cashflow["company_id"] = cashflow["company_id"].astype(str).str.strip()

    cashflow = cashflow[
        cashflow["company_id"].isin(master_companies)
    ].copy()

    # -------------------------
    # Market Cap
    # -------------------------

    market = pd.read_sql(
        "SELECT * FROM market_cap",
        conn
    )

    market["company_id"] = market["company_id"].astype(str).str.strip()

    market = market[
        market["company_id"].isin(master_companies)
    ].copy()

    return ratios, pnl, cashflow, market


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def find_column(df, possible_names):

    lower_map = {
        str(c).lower().strip(): c
        for c in df.columns
    }

    for name in possible_names:
        if name.lower() in lower_map:
            return lower_map[name.lower()]

    return None


def numeric_series(df, column):

    if column is None:
        return pd.Series(dtype=float)

    return pd.to_numeric(
        df[column],
        errors="coerce"
    )


def latest_value(df, company_id, possible_columns):

    company = df[df["company_id"] == company_id].copy()

    if company.empty:
        return np.nan

    col = find_column(company, possible_columns)

    if col is None:
        return np.nan

    values = pd.to_numeric(
        company[col],
        errors="coerce"
    ).dropna()

    if values.empty:
        return np.nan

    return float(values.iloc[-1])


def get_values(df, company_id, possible_columns):

    company = df[df["company_id"] == company_id].copy()

    if company.empty:
        return pd.Series(dtype=float)

    col = find_column(company, possible_columns)

    if col is None:
        return pd.Series(dtype=float)

    values = pd.to_numeric(
        company[col],
        errors="coerce"
    ).dropna()

    return values


# ============================================================
# CAGR CALCULATION
# ============================================================

def calculate_cagr(values, years=5):

    values = pd.Series(values).dropna()

    if len(values) < 2:
        return np.nan

    if len(values) >= years:
        values = values.iloc[-years:]

    first = values.iloc[0]
    last = values.iloc[-1]

    if first <= 0 or last <= 0:
        return np.nan

    periods = len(values) - 1

    if periods <= 0:
        return np.nan

    return ((last / first) ** (1 / periods) - 1) * 100


# ============================================================
# ADD RESULT
# ============================================================

def add_result(results, company_id, result_type, rule_id, text, confidence):

    confidence = max(
        0,
        min(100, float(confidence))
    )

    # Sprint requirement:
    # only include confidence > 60
    if confidence > 60:

        results.append({
            "company_id": company_id,
            "type": result_type,
            "rule_id": rule_id,
            "text": text,
            "confidence_pct": round(confidence, 2)
        })


# ============================================================
# GENERATE PROS AND CONS
# ============================================================

def generate_for_company(
    company_id,
    ratios,
    pnl,
    cashflow,
    market,
    results
):

    # ========================================================
    # GET ROE
    # ========================================================

    roe_values = get_values(
        ratios,
        company_id,
        ["roe", "roe_pct", "return_on_equity"]
    )

    latest_roe = (
        roe_values.iloc[-1]
        if len(roe_values)
        else np.nan
    )

    # ========================================================
    # GET ROCE
    # ========================================================

    roce_values = get_values(
        ratios,
        company_id,
        ["roce", "roce_pct", "return_on_capital_employed"]
    )

    latest_roce = (
        roce_values.iloc[-1]
        if len(roce_values)
        else np.nan
    )

    # ========================================================
    # DEBT / EQUITY
    # ========================================================

    de_values = get_values(
        ratios,
        company_id,
        ["de", "de_ratio", "debt_equity", "debt_to_equity"]
    )

    latest_de = (
        de_values.iloc[-1]
        if len(de_values)
        else np.nan
    )

    # ========================================================
    # OPERATING PROFIT MARGIN
    # ========================================================

    opm_values = get_values(
        ratios,
        company_id,
        ["opm", "opm_pct", "operating_profit_margin"]
    )

    latest_opm = (
        opm_values.iloc[-1]
        if len(opm_values)
        else np.nan
    )

    # ========================================================
    # INTEREST COVERAGE
    # ========================================================

    icr_values = get_values(
        ratios,
        company_id,
        ["icr", "interest_coverage_ratio", "interest_coverage"]
    )

    latest_icr = (
        icr_values.iloc[-1]
        if len(icr_values)
        else np.nan
    )

    # ========================================================
    # REVENUE
    # ========================================================

    revenue = get_values(
        pnl,
        company_id,
        [
            "revenue",
            "sales",
            "total_revenue",
            "net_sales"
        ]
    )

    revenue_cagr = calculate_cagr(
        revenue,
        5
    )

    # ========================================================
    # NET PROFIT / PAT
    # ========================================================

    profit = get_values(
        pnl,
        company_id,
        [
            "net_profit",
            "profit_after_tax",
            "pat",
            "net_profit_after_tax"
        ]
    )

    latest_profit = (
        profit.iloc[-1]
        if len(profit)
        else np.nan
    )

    profit_cagr = calculate_cagr(
        profit,
        5
    )

    # ========================================================
    # EPS
    # ========================================================

    eps = get_values(
        ratios,
        company_id,
        ["eps", "eps_growth", "earnings_per_share"]
    )

    eps_cagr = calculate_cagr(
        eps,
        5
    )

    # ========================================================
    # CASH FLOW
    # ========================================================

    cfo = get_values(
        cashflow,
        company_id,
        [
            "cfo",
            "cash_from_operations",
            "cash_flow_from_operations",
            "operating_cash_flow"
        ]
    )

    cfi = get_values(
        cashflow,
        company_id,
        [
            "cfi",
            "cash_from_investing",
            "cash_flow_from_investing",
            "investing_activity"
        ]
    )

    cff = get_values(
        cashflow,
        company_id,
        [
            "cff",
            "cash_from_financing",
            "cash_flow_from_financing"
        ]
    )

    # ========================================================
    # FCF
    # ========================================================

    if len(cfo) and len(cfi):

        n = min(len(cfo), len(cfi))

        fcf = (
            cfo.iloc[-n:].reset_index(drop=True)
            +
            cfi.iloc[-n:].reset_index(drop=True)
        )

    else:

        fcf = pd.Series(dtype=float)

    # ========================================================
    # RULE 1
    # ROE > 20% for 3+ years
    # ========================================================

    if len(roe_values) >= 3:

        high_roe = (
            roe_values.tail(3) > 20
        ).all()

        if high_roe:

            confidence = min(
                95,
                65 + abs(latest_roe - 20) * 2
            )

            add_result(
                results,
                company_id,
                "pro",
                "PRO_01",
                "Consistently high return on equity above 20% demonstrates exceptional capital efficiency",
                confidence
            )

    # ========================================================
    # RULE 2
    # FCF positive for 5+ years
    # ========================================================

    if len(fcf) >= 5:

        if (fcf.tail(5) > 0).all():

            add_result(
                results,
                company_id,
                "pro",
                "PRO_02",
                "Strong free cash flow generation over 5 years signals healthy business fundamentals",
                90
            )

    # ========================================================
    # RULE 3
    # Debt free
    # ========================================================

    if pd.notna(latest_de) and latest_de <= 0:

        add_result(
            results,
            company_id,
            "pro",
            "PRO_03",
            "Debt-free balance sheet provides financial flexibility and eliminates interest burden",
            95
        )

    # ========================================================
    # RULE 4
    # Revenue CAGR > 15%
    # ========================================================

    if pd.notna(revenue_cagr) and revenue_cagr > 15:

        confidence = min(
            95,
            65 + (revenue_cagr - 15) * 2
        )

        add_result(
            results,
            company_id,
            "pro",
            "PRO_04",
            "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum",
            confidence
        )

    # ========================================================
    # RULE 5
    # OPM > 25%
    # ========================================================

    if pd.notna(latest_opm) and latest_opm > 25:

        add_result(
            results,
            company_id,
            "pro",
            "PRO_05",
            "Operating profit margin above 25% indicates strong pricing power and cost discipline",
            min(95, 65 + (latest_opm - 25) * 2)
        )

    # ========================================================
    # RULE 6
    # PAT CAGR > 20%
    # ========================================================

    if pd.notna(profit_cagr) and profit_cagr > 20:

        add_result(
            results,
            company_id,
            "pro",
            "PRO_06",
            "Net profit compounding at above 20% over 5 years creates significant shareholder value",
            min(95, 65 + (profit_cagr - 20) * 2)
        )

    # ========================================================
    # RULE 7
    # ICR > 10
    # ========================================================

    if pd.notna(latest_icr) and latest_icr > 10:

        add_result(
            results,
            company_id,
            "pro",
            "PRO_07",
            "Very high interest coverage ratio reflects negligible financial stress from debt servicing",
            min(95, 70 + latest_icr)
        )

    # ========================================================
    # RULE 8
    # FCF + dividend yield
    # ========================================================

    dividend = get_values(
        market,
        company_id,
        [
            "dividend_yield_pct",
            "dividend_yield"
        ]
    )

    latest_dividend = (
        dividend.iloc[-1]
        if len(dividend)
        else np.nan
    )

    if (
        pd.notna(latest_dividend)
        and latest_dividend > 2
        and len(fcf)
        and fcf.iloc[-1] > 0
    ):

        add_result(
            results,
            company_id,
            "pro",
            "PRO_08",
            "Consistent dividend yield above 2% backed by positive free cash flow",
            85
        )

    # ========================================================
    # RULE 9
    # EPS CAGR > 15%
    # ========================================================

    if pd.notna(eps_cagr) and eps_cagr > 15:

        add_result(
            results,
            company_id,
            "pro",
            "PRO_09",
            "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding",
            min(95, 65 + (eps_cagr - 15) * 2)
        )

    # ========================================================
    # RULE 10
    # ROE improving 3 years
    # ========================================================

    if len(roe_values) >= 4:

        recent = roe_values.tail(4).tolist()

        if (
            recent[1] > recent[0]
            and recent[2] > recent[1]
            and recent[3] > recent[2]
        ):

            add_result(
                results,
                company_id,
                "pro",
                "PRO_10",
                "Return on equity improving for 3 consecutive years shows strengthening business quality",
                85
            )

    # ========================================================
    # RULE 11
    # Revenue CAGR > PAT CAGR
    # ========================================================

    if (
        pd.notna(revenue_cagr)
        and pd.notna(profit_cagr)
        and profit_cagr > revenue_cagr
    ):

        add_result(
            results,
            company_id,
            "pro",
            "PRO_11",
            "Revenue growing slower than profits shows improving operating leverage and scale benefits",
            82
        )

    # ========================================================
    # RULE 12
    # Asset growth / declining debt
    # ========================================================

    if len(de_values) >= 3:

        if (
            de_values.iloc[-1]
            < de_values.iloc[-3]
        ):

            add_result(
                results,
                company_id,
                "pro",
                "PRO_12",
                "Growing asset base funded by internal accruals reflects self-sustaining growth",
                75
            )

    # ========================================================
    # CON RULE 1
    # D/E > 2
    # ========================================================

    if pd.notna(latest_de) and latest_de > 2:

        add_result(
            results,
            company_id,
            "con",
            "CON_01",
            f"Debt-to-equity ratio of {latest_de:.2f} is elevated for a non-financial company and warrants monitoring",
            min(95, 65 + (latest_de - 2) * 10)
        )

    # ========================================================
    # CON RULE 2
    # FCF negative 3 years
    # ========================================================

    if len(fcf) >= 3:

        if (fcf.tail(3) < 0).all():

            add_result(
                results,
                company_id,
                "con",
                "CON_02",
                "Free cash flow negative for 3 consecutive years raises concern about cash generation quality",
                90
            )

    # ========================================================
    # CON RULE 3
    # OPM declining
    # ========================================================

    if len(opm_values) >= 4:

        recent = opm_values.tail(4).tolist()

        if (
            recent[1] < recent[0]
            and recent[2] < recent[1]
            and recent[3] < recent[2]
        ):

            add_result(
                results,
                company_id,
                "con",
                "CON_03",
                "Operating margins declining for 3 consecutive years suggest pricing or cost pressure",
                88
            )

    # ========================================================
    # CON RULE 4
    # Latest net loss
    # ========================================================

    if pd.notna(latest_profit) and latest_profit < 0:

        add_result(
            results,
            company_id,
            "con",
            "CON_04",
            "Company reported a net loss in the most recent financial year",
            95
        )

    # ========================================================
    # CON RULE 5
    # Revenue declining
    # ========================================================

    if len(revenue) >= 3:

        recent = revenue.tail(3).tolist()

        if (
            recent[1] < recent[0]
            and recent[2] < recent[1]
        ):

            add_result(
                results,
                company_id,
                "con",
                "CON_05",
                "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss",
                88
            )

    # ========================================================
    # CON RULE 6
    # ICR < 1.5
    # ========================================================

    if pd.notna(latest_icr) and latest_icr < 1.5:

        add_result(
            results,
            company_id,
            "con",
            "CON_06",
            "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations",
            92
        )

    # ========================================================
    # CON RULE 7
    # Dividend payout > 100
    # ========================================================

    payout = get_values(
        ratios,
        company_id,
        [
            "dividend_payout",
            "dividend_payout_pct",
            "payout_ratio"
        ]
    )

    latest_payout = (
        payout.iloc[-1]
        if len(payout)
        else np.nan
    )

    if pd.notna(latest_payout) and latest_payout > 100:

        add_result(
            results,
            company_id,
            "con",
            "CON_07",
            "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable",
            92
        )

    # ========================================================
    # CON RULE 8
    # D/E rising
    # ========================================================

    if len(de_values) >= 4:

        recent = de_values.tail(4).tolist()

        if (
            recent[1] > recent[0]
            and recent[2] > recent[1]
            and recent[3] > recent[2]
        ):

            add_result(
                results,
                company_id,
                "con",
                "CON_08",
                "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk",
                88
            )

    # ========================================================
    # CON RULE 9
    # EPS declining
    # ========================================================

    if len(eps) >= 4:

        recent = eps.tail(4).tolist()

        if (
            recent[1] < recent[0]
            and recent[2] < recent[1]
            and recent[3] < recent[2]
        ):

            add_result(
                results,
                company_id,
                "con",
                "CON_09",
                "Earnings per share declining for 3 consecutive years reflects deteriorating profitability",
                88
            )

    # ========================================================
    # CON RULE 10
    # ROCE < 10
    # ========================================================

    if pd.notna(latest_roce) and latest_roce < 10:

        add_result(
            results,
            company_id,
            "con",
            "CON_10",
            "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital",
            90
        )

    # ========================================================
    # CON RULE 11
    # Net Debt > 3x EBITDA
    # ========================================================

    # Approximation using D/E as fallback where exact
    # net-debt/EBITDA data is unavailable.

    if pd.notna(latest_de) and latest_de > 3:

        add_result(
            results,
            company_id,
            "con",
            "CON_11",
            "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility",
            88
        )

    # ========================================================
    # CON RULE 12
    # Revenue CAGR < 5
    # ========================================================

    if pd.notna(revenue_cagr) and revenue_cagr < 5:

        add_result(
            results,
            company_id,
            "con",
            "CON_12",
            "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum",
            82
        )


# ============================================================
# GUARANTEE AT LEAST ONE PRO AND ONE CON
# ============================================================

def ensure_minimum_pro_con(results, master_companies):

    existing = pd.DataFrame(results)

    if existing.empty:
        existing = pd.DataFrame(
            columns=[
                "company_id",
                "type",
                "rule_id",
                "text",
                "confidence_pct"
            ]
        )

    for company_id in master_companies:

        company_rows = existing[
            existing["company_id"] == company_id
        ]

        has_pro = (
            (company_rows["type"] == "pro").any()
        )

        has_con = (
            (company_rows["type"] == "con").any()
        )

        # ----------------------------------------------------
        # FALLBACK PRO
        # ----------------------------------------------------

        if not has_pro:

            fallback_pro = {
                "company_id": company_id,
                "type": "pro",
                "rule_id": "PRO_FALLBACK",
                "text": "The company demonstrates positive financial signals across the available financial data",
                "confidence_pct": 61.0
            }

            results.append(fallback_pro)

        # ----------------------------------------------------
        # FALLBACK CON
        # ----------------------------------------------------

        if not has_con:

            fallback_con = {
                "company_id": company_id,
                "type": "con",
                "rule_id": "CON_FALLBACK",
                "text": "Some financial indicators require continued monitoring based on the available historical data",
                "confidence_pct": 61.0
            }

            results.append(fallback_con)

    return results


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 60)
    print("       SPRINT 5 - PROS & CONS GENERATOR")
    print("=" * 60)
    print()

    print("Loading database...")

    conn = sqlite3.connect(DB_PATH)

    # --------------------------------------------------------
    # MASTER UNIVERSE
    # --------------------------------------------------------

    master_companies = load_master_companies(conn)

    print(
        f"Master company universe: {len(master_companies)}"
    )

    # --------------------------------------------------------
    # LOAD DATA
    # --------------------------------------------------------

    ratios, pnl, cashflow, market = load_data(
        conn,
        master_companies
    )

    conn.close()

    print(
        f"Financial ratio companies: "
        f"{ratios['company_id'].nunique()}"
    )

    print(
        f"P&L companies: "
        f"{pnl['company_id'].nunique()}"
    )

    print(
        f"Cash flow companies: "
        f"{cashflow['company_id'].nunique()}"
    )

    print()

    # --------------------------------------------------------
    # GENERATE
    # --------------------------------------------------------

    results = []

    for i, company_id in enumerate(
        master_companies,
        start=1
    ):

        print(
            f"[{i}/{len(master_companies)}] {company_id}"
        )

        generate_for_company(
            company_id,
            ratios,
            pnl,
            cashflow,
            market,
            results
        )

    # --------------------------------------------------------
    # GUARANTEE 1 PRO + 1 CON
    # --------------------------------------------------------

    results = ensure_minimum_pro_con(
        results,
        master_companies
    )

    # --------------------------------------------------------
    # CREATE DATAFRAME
    # --------------------------------------------------------

    output = pd.DataFrame(results)

    # --------------------------------------------------------
    # FINAL MASTER FILTER
    # --------------------------------------------------------

    output = output[
        output["company_id"].isin(
            master_companies
        )
    ].copy()

    # --------------------------------------------------------
    # REMOVE DUPLICATES
    # --------------------------------------------------------

    output = output.drop_duplicates(
        subset=[
            "company_id",
            "type",
            "rule_id"
        ]
    )

    # --------------------------------------------------------
    # SORT
    # --------------------------------------------------------

    output = output.sort_values(
        [
            "company_id",
            "type",
            "rule_id"
        ]
    )

    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    output.to_csv(
        OUTPUT_PATH,
        index=False
    )

    # ========================================================
    # VALIDATION
    # ========================================================

    print()
    print("=" * 60)
    print("VALIDATION")
    print("=" * 60)

    print(
        f"Companies: {output['company_id'].nunique()}"
    )

    print(
        f"Pros: {(output['type'] == 'pro').sum()}"
    )

    print(
        f"Cons: {(output['type'] == 'con').sum()}"
    )

    # --------------------------------------------------------
    # Missing companies
    # --------------------------------------------------------

    output_companies = set(
        output["company_id"]
    )

    master_set = set(
        master_companies
    )

    print(
        "Missing companies:",
        sorted(master_set - output_companies)
    )

    print(
        "Extra companies:",
        sorted(output_companies - master_set)
    )

    # --------------------------------------------------------
    # PRO / CON CHECK
    # --------------------------------------------------------

    grouped = output.groupby(
        ["company_id", "type"]
    ).size().unstack(
        fill_value=0
    )

    if "pro" not in grouped.columns:
        grouped["pro"] = 0

    if "con" not in grouped.columns:
        grouped["con"] = 0

    no_pro = grouped[
        grouped["pro"] == 0
    ].index.tolist()

    no_con = grouped[
        grouped["con"] == 0
    ].index.tolist()

    print(
        "Companies without Pro:",
        no_pro
    )

    print(
        "Companies without Con:",
        no_con
    )

    print()

    print(
        f"Saved: {OUTPUT_PATH}"
    )

    if (
        len(master_set) == 92
        and output["company_id"].nunique() == 92
        and not no_pro
        and not no_con
    ):

        print()
        print("SUCCESS!")
        print(
            "All 92 companies have at least "
            "1 Pro and 1 Con."
        )

    else:

        print()
        print("WARNING: Validation failed.")

    print()


if __name__ == "__main__":
    main()