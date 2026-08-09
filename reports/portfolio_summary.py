import os
import sqlite3
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.units import mm


DB_PATH = "db/nifty100.db"
OUTPUT_DIR = "reports/portfolio"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "portfolio_summary.pdf"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# DATABASE
# ============================================================

def load_data():

    conn = sqlite3.connect(DB_PATH)

    sectors = pd.read_sql(
        """
        SELECT
            company_id,
            broad_sector,
            sub_sector
        FROM sectors
        """,
        conn,
    )

    ratios = pd.read_sql(
        """
        SELECT *
        FROM financial_ratios
        """,
        conn,
    )

    market_cap = pd.read_sql(
        """
        SELECT *
        FROM market_cap
        """,
        conn,
    )

    conn.close()

    return sectors, ratios, market_cap


# ============================================================
# HELPERS
# ============================================================

def find_column(df, candidates):

    for column in candidates:

        if column in df.columns:
            return column

    return None


def latest_two_years(df):

    if df.empty:
        return df

    if "year" not in df.columns:
        return df

    df = df.copy()

    df["year_sort"] = pd.to_numeric(
        df["year"],
        errors="coerce"
    )

    df = df.sort_values(
        ["company_id", "year_sort"]
    )

    result = (
        df.groupby("company_id")
        .tail(2)
        .copy()
    )

    return result


def format_value(value):

    if value is None:
        return "N/A"

    if pd.isna(value):
        return "N/A"

    try:
        return f"{float(value):.2f}"
    except Exception:
        return str(value)


def trend_arrow(previous, current):

    if previous is None or current is None:
        return "→"

    if pd.isna(previous) or pd.isna(current):
        return "→"

    try:

        previous = float(previous)
        current = float(current)

        if previous == 0:
            return "→"

        change_pct = (
            (current - previous)
            / abs(previous)
        ) * 100

        if change_pct > 2:
            return "↑"

        if change_pct < -2:
            return "↓"

        return "→"

    except Exception:

        return "→"


def get_company_years(ratios, ticker):

    data = ratios[
        ratios["company_id"] == ticker
    ].copy()

    if data.empty:
        return data

    if "year" in data.columns:

        data["year_sort"] = pd.to_numeric(
            data["year"],
            errors="coerce"
        )

        data = data.sort_values(
            "year_sort"
        )

    return data.tail(2)


# ============================================================
# PDF STYLES
# ============================================================

def create_styles():

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="PortfolioTitle",
            parent=styles["Title"],
            fontSize=22,
            leading=26,
            alignment=TA_CENTER,
            spaceAfter=10,
        )
    )

    styles.add(
        ParagraphStyle(
            name="CompanyTitle",
            parent=styles["Heading1"],
            fontSize=18,
            leading=22,
            spaceAfter=6,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            parent=styles["Heading2"],
            fontSize=12,
            leading=15,
            spaceBefore=8,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallText",
            parent=styles["BodyText"],
            fontSize=7,
            leading=9,
        )
    )

    return styles


# ============================================================
# COMPANY PAGE
# ============================================================

def build_company_page(
    ticker,
    company_info,
    ratios,
    market_cap,
    styles,
):

    story = []

    company_name = ticker

    if not company_info.empty:

        row = company_info.iloc[0]

        company_name = str(
            row.get("company_id", ticker)
        )

        sector = str(
            row.get("broad_sector", "Unknown")
        )

        sub_sector = str(
            row.get("sub_sector", "Unknown")
        )

    else:

        sector = "Unknown"
        sub_sector = "Unknown"


    # --------------------------------------------------------
    # HEADER
    # --------------------------------------------------------

    story.append(
        Paragraph(
            f"{company_name} ({ticker})",
            styles["CompanyTitle"],
        )
    )

    story.append(
        Paragraph(
            f"Sector: {sector} | "
            f"Sub-sector: {sub_sector}",
            styles["BodyText"],
        )
    )

    story.append(Spacer(1, 8))


    # --------------------------------------------------------
    # LATEST RATIOS
    # --------------------------------------------------------

    company_ratios = ratios[
        ratios["company_id"] == ticker
    ].copy()

    if not company_ratios.empty and "year" in company_ratios.columns:

        company_ratios["year_sort"] = pd.to_numeric(
            company_ratios["year"],
            errors="coerce"
        )

        company_ratios = company_ratios.sort_values(
            "year_sort"
        )

    latest = (
        company_ratios.tail(1)
        if not company_ratios.empty
        else pd.DataFrame()
    )

    previous = (
        company_ratios.tail(2).head(1)
        if len(company_ratios) >= 2
        else pd.DataFrame()
    )


    # --------------------------------------------------------
    # COLUMN DETECTION
    # --------------------------------------------------------

    roe_col = find_column(
        company_ratios,
        [
            "roe",
            "roe_pct",
            "return_on_equity",
        ],
    )

    roce_col = find_column(
        company_ratios,
        [
            "roce",
            "roce_pct",
            "return_on_capital_employed",
        ],
    )

    opm_col = find_column(
        company_ratios,
        [
            "opm",
            "opm_pct",
            "operating_profit_margin",
        ],
    )

    de_col = find_column(
        company_ratios,
        [
            "de_ratio",
            "debt_to_equity",
            "de",
        ],
    )

    pe_col = find_column(
        company_ratios,
        [
            "pe_ratio",
            "pe",
        ],
    )

    pb_col = find_column(
        company_ratios,
        [
            "pb_ratio",
            "pb",
        ],
    )


    def value(column):

        if latest.empty or column is None:
            return None

        return latest.iloc[0].get(column)


    def previous_value(column):

        if previous.empty or column is None:
            return None

        return previous.iloc[0].get(column)


    # --------------------------------------------------------
    # TOP 6 KPIs
    # --------------------------------------------------------

    kpis = [
        [
            "ROE",
            format_value(value(roe_col)),
            trend_arrow(
                previous_value(roe_col),
                value(roe_col),
            ),
        ],
        [
            "ROCE",
            format_value(value(roce_col)),
            trend_arrow(
                previous_value(roce_col),
                value(roce_col),
            ),
        ],
        [
            "OPM",
            format_value(value(opm_col)),
            trend_arrow(
                previous_value(opm_col),
                value(opm_col),
            ),
        ],
        [
            "Debt / Equity",
            format_value(value(de_col)),
            trend_arrow(
                previous_value(de_col),
                value(de_col),
            ),
        ],
        [
            "P/E",
            format_value(value(pe_col)),
            trend_arrow(
                previous_value(pe_col),
                value(pe_col),
            ),
        ],
        [
            "P/B",
            format_value(value(pb_col)),
            trend_arrow(
                previous_value(pb_col),
                value(pb_col),
            ),
        ],
    ]


    kpi_table_data = [
        ["KPI", "Latest", "Trend"]
    ] + kpis


    kpi_table = Table(
        kpi_table_data,
        colWidths=[
            50 * mm,
            45 * mm,
            25 * mm,
        ],
    )


    kpi_table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#1F3A5F"),
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold",
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.grey,
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "ALIGN",
                    (1, 1),
                    (-1, -1),
                    "CENTER",
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#F4F6F8"),
                    ],
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
            ]
        )
    )


    story.append(
        Paragraph(
            "Top 6 KPIs",
            styles["SectionTitle"],
        )
    )

    story.append(kpi_table)

    story.append(Spacer(1, 15))


    # --------------------------------------------------------
    # MARKET CAP
    # --------------------------------------------------------

    company_market = market_cap[
        market_cap["company_id"] == ticker
    ].copy()

    if not company_market.empty:

        if "year" in company_market.columns:

            company_market = company_market.sort_values(
                "year"
            )

        latest_market = company_market.tail(1)

    else:

        latest_market = pd.DataFrame()


    market_data = [
        ["Market Metric", "Latest Value"]
    ]


    if not latest_market.empty:

        row = latest_market.iloc[0]

        for label, column in [
            (
                "Market Cap",
                "market_cap_crore",
            ),
            (
                "Enterprise Value",
                "enterprise_value_crore",
            ),
            (
                "Dividend Yield %",
                "dividend_yield_pct",
            ),
        ]:

            if column in latest_market.columns:

                market_data.append(
                    [
                        label,
                        format_value(
                            row[column]
                        ),
                    ]
                )


    market_table = Table(
        market_data,
        colWidths=[
            70 * mm,
            50 * mm,
        ],
    )


    market_table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#1F3A5F"),
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold",
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.grey,
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )


    if len(market_data) > 1:

        story.append(
            Paragraph(
                "Market Snapshot",
                styles["SectionTitle"],
            )
        )

        story.append(market_table)

        story.append(Spacer(1, 15))


    # --------------------------------------------------------
    # DATA COVERAGE
    # --------------------------------------------------------

    story.append(
        Paragraph(
            "Data Coverage",
            styles["SectionTitle"],
        )
    )

    years = 0

    if not company_ratios.empty:

        if "year" in company_ratios.columns:

            years = company_ratios["year"].nunique()

    story.append(
        Paragraph(
            f"Financial ratio records available: "
            f"{len(company_ratios)}<br/>"
            f"Distinct years covered: {years}<br/>"
            f"Latest available financial data used "
            f"for KPI summary.",
            styles["BodyText"],
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "Trend arrows: ↑ improved by more than 2%, "
            "↓ declined by more than 2%, "
            "→ approximately flat within 2%.",
            styles["SmallText"],
        )
    )

    return story


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)
    print("PORTFOLIO SUMMARY PDF")
    print("=" * 60)

    print("\nLoading database...")

    sectors, ratios, market_cap = load_data()

    print(
        f"Master companies: "
        f"{sectors['company_id'].nunique()}"
    )

    # --------------------------------------------------------
    # MASTER UNIVERSE
    # --------------------------------------------------------

    companies = (
        sectors["company_id"]
        .dropna()
        .drop_duplicates()
        .sort_values()
        .tolist()
    )

    print(
        f"Companies to process: {len(companies)}"
    )

    styles = create_styles()

    # --------------------------------------------------------
    # PDF DOCUMENT
    # --------------------------------------------------------

    doc = SimpleDocTemplate(
        OUTPUT_FILE,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    story = []

    # --------------------------------------------------------
    # COVER
    # --------------------------------------------------------

    story.append(
        Paragraph(
            "NIFTY 100 Portfolio Summary",
            styles["PortfolioTitle"],
        )
    )

    story.append(
        Paragraph(
            "Sprint 5 — Financial Intelligence Report",
            styles["BodyText"],
        )
    )

    story.append(Spacer(1, 15))

    story.append(
        Paragraph(
            f"Total companies covered: "
            f"{len(companies)}",
            styles["BodyText"],
        )
    )

    story.append(
        Paragraph(
            "Each company page contains the latest "
            "six KPIs, market snapshot and year-over-year "
            "trend indicators.",
            styles["BodyText"],
        )
    )

    story.append(PageBreak())

    # --------------------------------------------------------
    # COMPANY PAGES
    # --------------------------------------------------------

    for index, ticker in enumerate(companies):

        print(
            f"[{index + 1}/{len(companies)}] {ticker}"
        )

        company_info = sectors[
            sectors["company_id"] == ticker
        ].copy()

        page = build_company_page(
            ticker,
            company_info,
            ratios,
            market_cap,
            styles,
        )

        story.extend(page)

        if index < len(companies) - 1:

            story.append(PageBreak())

    # --------------------------------------------------------
    # BUILD
    # --------------------------------------------------------

    print("\nBuilding PDF...")

    doc.build(story)

    print("\n" + "=" * 60)
    print("PORTFOLIO SUMMARY COMPLETE")
    print("=" * 60)

    print(
        f"Companies: {len(companies)}"
    )

    print(
        f"Output: {OUTPUT_FILE}"
    )

    print(
        f"Size: {os.path.getsize(OUTPUT_FILE):,} bytes"
    )


if __name__ == "__main__":
    main()