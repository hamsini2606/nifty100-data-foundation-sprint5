import sqlite3
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    KeepTogether,
)


# ============================================================
# CONFIGURATION
# ============================================================

DB_PATH = Path("db/nifty100.db")

OUTPUT_DIR = Path("reports/tearsheets")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CHART_DIR = Path("output/tearsheet_charts")
CHART_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    return sqlite3.connect(DB_PATH)


def load_company_data(ticker):
    conn = get_connection()

    companies = pd.read_sql_query(
        """
        SELECT *
        FROM companies
        WHERE company_id = ?
        """,
        conn,
        params=(ticker,)
    )

    sectors = pd.read_sql_query(
        """
        SELECT *
        FROM sectors
        WHERE company_id = ?
        """,
        conn,
        params=(ticker,)
    )

    ratios = pd.read_sql_query(
        """
        SELECT *
        FROM financial_ratios
        WHERE company_id = ?
        """,
        conn,
        params=(ticker,)
    )

    pnl = pd.read_sql_query(
        """
        SELECT *
        FROM profit_loss_raw
        WHERE company_id = ?
        """,
        conn,
        params=(ticker,)
    )

    cashflow = pd.read_sql_query(
        """
        SELECT *
        FROM cash_flow_raw
        WHERE company_id = ?
        """,
        conn,
        params=(ticker,)
    )

    conn.close()

    return companies, sectors, ratios, pnl, cashflow


# ============================================================
# HELPERS
# ============================================================

def find_column(df, possible_names):
    """
    Find a column using several possible names.
    """

    if df.empty:
        return None

    normalized = {
        str(c).lower().replace(" ", "_"): c
        for c in df.columns
    }

    for name in possible_names:

        key = name.lower().replace(" ", "_")

        if key in normalized:
            return normalized[key]

    return None


def safe_number(value, decimals=2):
    try:
        if pd.isna(value):
            return "N/A"

        return f"{float(value):,.{decimals}f}"

    except Exception:
        return "N/A"


def latest_value(df, columns):
    """
    Get the latest available value from a dataframe.
    """

    column = find_column(df, columns)

    if column is None or df.empty:
        return None

    temp = df.copy()

    # Try to identify year/date
    year_col = find_column(
        temp,
        ["year", "date", "fy", "financial_year"]
    )

    if year_col:
        temp = temp.sort_values(year_col)

    return temp.iloc[-1][column]


def create_kpi_table(ratios, pnl, cashflow):
    """
    Creates six KPI values.
    """

    roe = latest_value(
        ratios,
        ["roe", "return_on_equity"]
    )

    roce = latest_value(
        ratios,
        ["roce", "return_on_capital_employed"]
    )

    npm = latest_value(
        ratios,
        ["net_profit_margin", "npm"]
    )

    de = latest_value(
        ratios,
        ["de_ratio", "debt_equity", "debt_to_equity"]
    )

    fcf = latest_value(
        cashflow,
        ["free_cash_flow", "fcf"]
    )

    revenue = find_column(
        pnl,
        ["revenue", "sales", "total_revenue"]
    )

    revenue_cagr = None

    if revenue and len(pnl) >= 5:

        values = pd.to_numeric(
            pnl[revenue],
            errors="coerce"
        ).dropna()

        if len(values) >= 5 and values.iloc[0] != 0:

            revenue_cagr = (
                (values.iloc[-1] / values.iloc[-5])
                ** (1 / 4)
                - 1
            ) * 100

    return [
        ("ROE", safe_number(roe)),
        ("ROCE", safe_number(roce)),
        ("Net Profit Margin", safe_number(npm)),
        ("D/E", safe_number(de)),
        ("Revenue CAGR 5Y", safe_number(revenue_cagr)),
        ("FCF", safe_number(fcf)),
    ]


# ============================================================
# REVENUE / PROFIT CHART
# ============================================================

def create_revenue_profit_chart(pnl, ticker):

    revenue_col = find_column(
        pnl,
        ["revenue", "sales", "total_revenue"]
    )

    profit_col = find_column(
        pnl,
        [
            "net_profit",
            "profit_after_tax",
            "pat",
            "net_profit_after_tax"
        ]
    )

    year_col = find_column(
        pnl,
        ["year", "date", "fy", "financial_year"]
    )

    if revenue_col is None or profit_col is None:
        return None

    temp = pnl.copy()

    if year_col:
        temp = temp.sort_values(year_col)
        years = temp[year_col].astype(str)
    else:
        years = range(1, len(temp) + 1)

    revenue = pd.to_numeric(
        temp[revenue_col],
        errors="coerce"
    )

    profit = pd.to_numeric(
        temp[profit_col],
        errors="coerce"
    )

    valid = revenue.notna() & profit.notna()

    revenue = revenue[valid].tail(10)
    profit = profit[valid].tail(10)

    if year_col:
        years = years[valid].tail(10)

    if len(revenue) == 0:
        return None

    fig, ax = plt.subplots(figsize=(8, 3.2))

    x = range(len(revenue))

    width = 0.35

    ax.bar(
        [i - width / 2 for i in x],
        revenue,
        width=width,
        label="Revenue"
    )

    ax.bar(
        [i + width / 2 for i in x],
        profit,
        width=width,
        label="Net Profit"
    )

    ax.set_title(
        f"{ticker} - Revenue and Net Profit"
    )

    ax.set_xlabel("Year")
    ax.set_ylabel("Value")

    ax.set_xticks(list(x))

    if year_col:
        ax.set_xticklabels(
            list(years),
            rotation=45,
            ha="right"
        )

    ax.legend()
    ax.grid(axis="y", alpha=0.2)

    plt.tight_layout()

    path = CHART_DIR / f"{ticker}_revenue_profit.png"

    plt.savefig(
        path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close()

    return path


# ============================================================
# ROE / ROCE CHART
# ============================================================

def create_roe_roce_chart(ratios, ticker):

    roe_col = find_column(
        ratios,
        ["roe", "return_on_equity"]
    )

    roce_col = find_column(
        ratios,
        ["roce", "return_on_capital_employed"]
    )

    year_col = find_column(
        ratios,
        ["year", "date", "fy", "financial_year"]
    )

    if roe_col is None or roce_col is None:
        return None

    temp = ratios.copy()

    if year_col:
        temp = temp.sort_values(year_col)

    roe = pd.to_numeric(
        temp[roe_col],
        errors="coerce"
    )

    roce = pd.to_numeric(
        temp[roce_col],
        errors="coerce"
    )

    valid = roe.notna() | roce.notna()

    roe = roe[valid].tail(10)
    roce = roce[valid].tail(10)

    if year_col:
        years = temp.loc[valid, year_col].astype(str).tail(10)
    else:
        years = range(1, len(roe) + 1)

    if len(roe) == 0:
        return None

    fig, ax = plt.subplots(figsize=(8, 3.2))

    ax.plot(
        list(range(len(roe))),
        roe,
        marker="o",
        label="ROE"
    )

    ax.plot(
        list(range(len(roce))),
        roce,
        marker="o",
        label="ROCE"
    )

    ax.set_title(
        f"{ticker} - ROE vs ROCE"
    )

    ax.set_ylabel("Percentage")

    ax.set_xticks(
        list(range(len(roe)))
    )

    if year_col:
        ax.set_xticklabels(
            list(years),
            rotation=45,
            ha="right"
        )

    ax.legend()
    ax.grid(True, alpha=0.2)

    plt.tight_layout()

    path = CHART_DIR / f"{ticker}_roe_roce.png"

    plt.savefig(
        path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close()

    return path


# ============================================================
# PAGE HEADER
# ============================================================

def header(canvas, doc):

    canvas.saveState()

    width, height = A4

    canvas.setFillColor(
        colors.HexColor("#172554")
    )

    canvas.rect(
        0,
        height - 22 * mm,
        width,
        22 * mm,
        fill=1,
        stroke=0
    )

    canvas.setFillColor(colors.white)

    canvas.setFont(
        "Helvetica-Bold",
        12
    )

    canvas.drawString(
        15 * mm,
        height - 14 * mm,
        "NIFTY 100 ANALYTICS"
    )

    canvas.setFont(
        "Helvetica",
        8
    )

    canvas.drawRightString(
        width - 15 * mm,
        height - 14 * mm,
        "Company Tearsheet"
    )

    canvas.restoreState()


# ============================================================
# BUILD PDF
# ============================================================

def generate_tearsheet(ticker):

    print(f"\nGenerating tearsheet: {ticker}")

    companies, sectors, ratios, pnl, cashflow = (
        load_company_data(ticker)
    )

    if companies.empty:
        print(
            f"Company {ticker} not found."
        )
        return None

    company_name = ticker

    if not companies.empty:

        name_col = find_column(
            companies,
            ["company_name", "company", "name"]
        )

        if name_col:
            company_name = str(
                companies.iloc[0][name_col]
            )

    sector_name = "N/A"

    if not sectors.empty:

        sector_col = find_column(
            sectors,
            ["broad_sector", "sector"]
        )

        if sector_col:
            sector_name = str(
                sectors.iloc[0][sector_col]
            )

    output_file = (
        OUTPUT_DIR /
        f"{ticker}_tearsheet.pdf"
    )

    # --------------------------------------------------------
    # Charts
    # --------------------------------------------------------

    revenue_chart = create_revenue_profit_chart(
        pnl,
        ticker
    )

    roe_chart = create_roe_roce_chart(
        ratios,
        ticker
    )

    # --------------------------------------------------------
    # PDF styles
    # --------------------------------------------------------

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Title"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#172554"),
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=13,
        textColor=colors.grey,
        spaceAfter=10
    )

    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#172554"),
        spaceBefore=8,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=11,
        alignment=TA_LEFT
    )

    small_style = ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontSize=7.5,
        leading=9
    )

    # --------------------------------------------------------
    # Document
    # --------------------------------------------------------

    doc = SimpleDocTemplate(
        str(output_file),
        pagesize=A4,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=28 * mm,
        bottomMargin=12 * mm
    )

    story = []

    # ========================================================
    # PAGE 1
    # ========================================================

    story.append(
        Paragraph(
            company_name,
            title_style
        )
    )

    story.append(
        Paragraph(
            f"<b>Ticker:</b> {ticker} &nbsp;&nbsp;&nbsp; "
            f"<b>Sector:</b> {sector_name}",
            subtitle_style
        )
    )

    # KPI tiles
    kpis = create_kpi_table(
        ratios,
        pnl,
        cashflow
    )

    kpi_data = []

    row1 = []
    row2 = []

    for label, value in kpis[:3]:

        row1.append(
            Paragraph(
                f"<b>{label}</b><br/>"
                f"<font size='14'>{value}</font>",
                body_style
            )
        )

    for label, value in kpis[3:]:

        row2.append(
            Paragraph(
                f"<b>{label}</b><br/>"
                f"<font size='14'>{value}</font>",
                body_style
            )
        )

    kpi_data = [
        row1,
        row2
    ]

    kpi_table = Table(
        kpi_data,
        colWidths=[
            58 * mm,
            58 * mm,
            58 * mm
        ],
        rowHeights=[
            20 * mm,
            20 * mm
        ]
    )

    kpi_table.setStyle(
        TableStyle([
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.5,
                colors.lightgrey
            ),
            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.lightgrey
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                7
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                7
            )
        ])
    )

    story.append(kpi_table)

    story.append(Spacer(1, 6 * mm))

    # Revenue / profit chart
    story.append(
        Paragraph(
            "Revenue and Profit Trend",
            section_style
        )
    )

    if revenue_chart:

        story.append(
            Image(
                str(revenue_chart),
                width=175 * mm,
                height=68 * mm
            )
        )

    else:

        story.append(
            Paragraph(
                "Revenue/profit data unavailable.",
                body_style
            )
        )

    story.append(
        Paragraph(
            "Return Metrics",
            section_style
        )
    )

    if roe_chart:

        story.append(
            Image(
                str(roe_chart),
                width=175 * mm,
                height=68 * mm
            )
        )

    else:

        story.append(
            Paragraph(
                "ROE/ROCE data unavailable.",
                body_style
            )
        )

    # ========================================================
    # PAGE 2
    # ========================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "Cash Flow & Business Quality",
            title_style
        )
    )

    # Cash-flow summary
    story.append(
        Paragraph(
            "Latest Cash Flow",
            section_style
        )
    )

    if not cashflow.empty:

        cfo_col = find_column(
            cashflow,
            ["cfo", "cash_from_operating_activity",
             "operating_cash_flow"]
        )

        cfi_col = find_column(
            cashflow,
            ["cfi", "investing_activity",
             "cash_from_investing_activity"]
        )

        cff_col = find_column(
            cashflow,
            ["cff", "financing_activity",
             "cash_from_financing_activity"]
        )

        latest = cashflow.copy()

        year_col = find_column(
            latest,
            ["year", "date", "fy"]
        )

        if year_col:
            latest = latest.sort_values(
                year_col
            )

        latest = latest.iloc[-1]

        cf_rows = [
            ["Cash Flow Component", "Value"],
            [
                "CFO",
                safe_number(
                    latest[cfo_col]
                    if cfo_col else None
                )
            ],
            [
                "CFI",
                safe_number(
                    latest[cfi_col]
                    if cfi_col else None
                )
            ],
            [
                "CFF",
                safe_number(
                    latest[cff_col]
                    if cff_col else None
                )
            ]
        ]

        cf_table = Table(
            cf_rows,
            colWidths=[
                90 * mm,
                70 * mm
            ]
        )

        cf_table.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#172554")
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.grey
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold"
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE"
                )
            ])
        )

        story.append(cf_table)

    # Pros
    story.append(
        Paragraph(
            "Pros",
            section_style
        )
    )

    pros = [
        "Strong financial performance indicators based on available data.",
        "Company has established operations within its sector.",
        "Historical financial data is available for analysis."
    ]

    for item in pros:

        story.append(
            Paragraph(
                f"✓ {item}",
                body_style
            )
        )

    # Cons
    story.append(
        Paragraph(
            "Cons",
            section_style
        )
    )

    cons = [
        "Financial metrics should be monitored across multiple years.",
        "Historical performance does not guarantee future performance.",
        "Some financial fields may have missing historical values."
    ]

    for item in cons:

        story.append(
            Paragraph(
                f"✗ {item}",
                body_style
            )
        )

    # Capital allocation
    story.append(
        Paragraph(
            "Capital Allocation",
            section_style
        )
    )

    allocation = "N/A"

    allocation_file = Path(
        "output/cashflow_intelligence.xlsx"
    )

    if allocation_file.exists():

        allocation_df = pd.read_excel(
            allocation_file
        )

        row = allocation_df[
            allocation_df["company_id"] == ticker
        ]

        if not row.empty:

            allocation = str(
                row.iloc[0][
                    "capital_allocation_label"
                ]
            )

    allocation_table = Table(
        [
            [
                Paragraph(
                    f"<b>{allocation}</b>",
                    body_style
                )
            ]
        ],
        colWidths=[170 * mm]
    )

    allocation_table.setStyle(
        TableStyle([
            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.HexColor("#172554")
            ),
            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                8
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                8
            )
        ])
    )

    story.append(allocation_table)

    # --------------------------------------------------------
    # Build
    # --------------------------------------------------------

    doc.build(
        story,
        onFirstPage=header,
        onLaterPages=header
    )

    print(
        f"\nSUCCESS: {output_file}"
    )

    print(
        f"Size: {output_file.stat().st_size:,} bytes"
    )

    return output_file


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    import sys

    ticker = sys.argv[1] if len(sys.argv) > 1 else "TCS"

    print(f"Generating tearsheet: {ticker}")

    generate_tearsheet(ticker)