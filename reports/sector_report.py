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
OUTPUT_DIR = "reports/sector"

os.makedirs(OUTPUT_DIR, exist_ok=True)


def load_data():
    conn = sqlite3.connect(DB_PATH)

    sectors = pd.read_sql(
        """
        SELECT
            company_id,
            broad_sector,
            sub_sector,
            market_cap_category,
            index_weight_pct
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


def find_column(df, candidates):
    for col in candidates:
        if col in df.columns:
            return col
    return None


def latest_rows(df, company_col="company_id"):
    if df.empty:
        return df

    if "year" in df.columns:
        df = df.sort_values(["company_id", "year"])

    return df.groupby(company_col, as_index=False).tail(1)


def create_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="SectorTitle",
            parent=styles["Title"],
            fontSize=20,
            leading=24,
            alignment=TA_CENTER,
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeader",
            parent=styles["Heading2"],
            fontSize=13,
            leading=16,
            spaceBefore=10,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="Small",
            parent=styles["BodyText"],
            fontSize=7.5,
            leading=9,
        )
    )

    return styles


def safe_median(df, column):
    if column is None or column not in df.columns:
        return None

    values = pd.to_numeric(df[column], errors="coerce").dropna()

    if values.empty:
        return None

    return round(values.median(), 2)


def build_sector_report(sector_name, sector_df, ratios, market_cap):
    styles = create_styles()

    safe_name = (
        str(sector_name)
        .replace("/", "_")
        .replace("\\", "_")
        .replace(" ", "_")
    )

    output_file = os.path.join(
        OUTPUT_DIR,
        f"{safe_name}_report.pdf"
    )

    doc = SimpleDocTemplate(
        output_file,
        pagesize=A4,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    story = []

    # --------------------------------------------------
    # TITLE
    # --------------------------------------------------

    story.append(
        Paragraph(
            f"{sector_name} — Sector Report",
            styles["SectorTitle"],
        )
    )

    story.append(
        Paragraph(
            f"Companies covered: {len(sector_df)}",
            styles["BodyText"],
        )
    )

    story.append(Spacer(1, 8))

    # --------------------------------------------------
    # SECTOR SUMMARY
    # --------------------------------------------------

    story.append(
        Paragraph(
            "Sector Summary",
            styles["SectionHeader"],
        )
    )

    latest_ratio = latest_rows(ratios)

    merged = sector_df.merge(
        latest_ratio,
        on="company_id",
        how="left",
        suffixes=("", "_ratio"),
    )

    # Possible financial ratio column names
    roe_col = find_column(
        merged,
        ["roe", "roe_pct", "return_on_equity"]
    )

    roce_col = find_column(
        merged,
        ["roce", "roce_pct", "return_on_capital_employed"]
    )

    opm_col = find_column(
        merged,
        ["opm", "opm_pct", "operating_profit_margin"]
    )

    de_col = find_column(
        merged,
        ["de_ratio", "debt_to_equity", "de"]
    )

    # Summary table
    summary_data = [
        ["Metric", "Sector Median"]
    ]

    metrics = [
        ("ROE (%)", roe_col),
        ("ROCE (%)", roce_col),
        ("OPM (%)", opm_col),
        ("Debt / Equity", de_col),
    ]

    for label, column in metrics:
        value = safe_median(merged, column)

        if value is None:
            value = "N/A"

        summary_data.append(
            [label, value]
        )

    summary_table = Table(
        summary_data,
        colWidths=[80 * mm, 55 * mm],
    )

    summary_table.setStyle(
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
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "FONTNAME",
                    (0, 1),
                    (-1, -1),
                    "Helvetica",
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F3F6F9")],
                ),
            ]
        )
    )

    story.append(summary_table)

    story.append(Spacer(1, 15))

    # --------------------------------------------------
    # COMPANY LIST
    # --------------------------------------------------

    story.append(
        Paragraph(
            "Companies in Sector",
            styles["SectionHeader"],
        )
    )

    company_data = [
        [
            "Company",
            "Sub-sector",
            "Market Cap",
            "Weight %",
            "ROE",
            "ROCE",
            "OPM",
            "D/E",
        ]
    ]

    for _, row in merged.sort_values("company_id").iterrows():

        def val(col):
            if col is None:
                return "N/A"

            value = row.get(col)

            if pd.isna(value):
                return "N/A"

            try:
                return f"{float(value):.2f}"
            except Exception:
                return str(value)

        company_data.append(
            [
                str(row.get("company_id", "")),
                str(row.get("sub_sector", "")),
                str(row.get("market_cap_category", "")),
                val("index_weight_pct"),
                val(roe_col),
                val(roce_col),
                val(opm_col),
                val(de_col),
            ]
        )

    company_table = Table(
        company_data,
        colWidths=[
            25 * mm,
            32 * mm,
            25 * mm,
            17 * mm,
            16 * mm,
            16 * mm,
            16 * mm,
            16 * mm,
            ],
        repeatRows=1,
    )

    company_table.setStyle(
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
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    6.5,
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.3,
                    colors.grey,
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#F5F5F5"),
                    ],
                ),
            ]
        )
    )

    story.append(company_table)

    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "Source: Nifty 100 financial database generated during the Bluestock Sprint.",
            styles["Small"],
        )
    )

    doc.build(story)

    return output_file


def main():

    print("=" * 60)
    print("SECTOR REPORT GENERATION")
    print("=" * 60)

    print("\nLoading database...")

    sectors, ratios, market_cap = load_data()

    print(f"Companies in sector table: {sectors['company_id'].nunique()}")
    print(
        f"Sectors found: {sectors['broad_sector'].nunique()}"
    )

    sector_names = sorted(
        sectors["broad_sector"]
        .dropna()
        .unique()
        .tolist()
    )

    generated = []

    for sector_name in sector_names:

        sector_df = sectors[
            sectors["broad_sector"] == sector_name
        ].copy()

        print(
            f"\nGenerating: {sector_name}"
        )

        try:

            output = build_sector_report(
                sector_name,
                sector_df,
                ratios,
                market_cap,
            )

            generated.append(output)

            print(
                f"  Companies: {len(sector_df)}"
            )

            print(
                f"  Saved: {output}"
            )

        except Exception as e:

            print(
                f"  ERROR: {e}"
            )

    print("\n" + "=" * 60)
    print("SECTOR REPORT GENERATION COMPLETE")
    print("=" * 60)

    print(
        f"Reports generated: {len(generated)}"
    )

    print(
        f"Output directory: {OUTPUT_DIR}"
    )


if __name__ == "__main__":
    main()