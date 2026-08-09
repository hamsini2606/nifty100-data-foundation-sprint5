import pandas as pd
from pathlib import Path


# ============================================================
# DAY 32 - CAPITAL ALLOCATION PATTERN CHANGES
# ============================================================

INPUT_FILE = Path("output/capital_allocation.csv")
OUTPUT_FILE = Path("output/pattern_changes.csv")


def main():

    print("=" * 60)
    print("CAPITAL ALLOCATION - PATTERN CHANGE ANALYSIS")
    print("=" * 60)

    # --------------------------------------------------------
    # 1. Load capital allocation data
    # --------------------------------------------------------

    if not INPUT_FILE.exists():
        print(f"ERROR: File not found: {INPUT_FILE}")
        return

    print("\nLoading:")
    print(INPUT_FILE)

    df = pd.read_csv(INPUT_FILE)

    print(f"Rows loaded: {len(df)}")
    print(f"Columns: {df.columns.tolist()}")

    # --------------------------------------------------------
    # 2. Clean columns
    # --------------------------------------------------------

    required_columns = [
        "company_id",
        "year",
        "pattern_label"
    ]

    for column in required_columns:
        if column not in df.columns:
            print(f"ERROR: Missing column: {column}")
            return

    df["company_id"] = (
        df["company_id"]
        .astype(str)
        .str.strip()
    )

    df["year"] = (
        df["year"]
        .astype(str)
        .str.strip()
    )

    df["pattern_label"] = (
        df["pattern_label"]
        .astype(str)
        .str.strip()
    )

    # --------------------------------------------------------
    # 3. Extract numeric year
    # --------------------------------------------------------

    df["year_num"] = pd.to_numeric(
        df["year"].str.extract(r"(\d{4})")[0],
        errors="coerce"
    )

    # Remove invalid years
    df = df.dropna(subset=["year_num"])

    df["year_num"] = df["year_num"].astype(int)

    # --------------------------------------------------------
    # 4. Sort by company and year
    # --------------------------------------------------------

    df = df.sort_values(
        ["company_id", "year_num"]
    ).reset_index(drop=True)

    print(f"\nValid rows after cleaning: {len(df)}")
    print(
        f"Companies: "
        f"{df['company_id'].nunique()}"
    )

    # --------------------------------------------------------
    # 5. Detect year-over-year pattern changes
    # --------------------------------------------------------

    changes = []

    for company_id, group in df.groupby("company_id"):

        group = (
            group
            .sort_values("year_num")
            .reset_index(drop=True)
        )

        for i in range(1, len(group)):

            previous = group.iloc[i - 1]
            current = group.iloc[i]

            previous_year = previous["year_num"]
            current_year = current["year_num"]

            # IMPORTANT:
            # Only compare consecutive years.
            # This prevents incorrect pairs such as
            # Mar 2014 -> Mar 2014.
            if current_year != previous_year + 1:
                continue

            previous_pattern = previous["pattern_label"]
            current_pattern = current["pattern_label"]

            # Record only actual changes
            if previous_pattern != current_pattern:

                changes.append({
                    "company_id": company_id,
                    "previous_year": previous["year"],
                    "current_year": current["year"],
                    "previous_pattern": previous_pattern,
                    "current_pattern": current_pattern,
                    "change": (
                        f"{previous_pattern} -> "
                        f"{current_pattern}"
                    )
                })

    # --------------------------------------------------------
    # 6. Create output DataFrame
    # --------------------------------------------------------

    result = pd.DataFrame(
        changes,
        columns=[
            "company_id",
            "previous_year",
            "current_year",
            "previous_pattern",
            "current_pattern",
            "change"
        ]
    )

    # --------------------------------------------------------
    # 7. Save output
    # --------------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result.to_csv(
        OUTPUT_FILE,
        index=False
    )

    # --------------------------------------------------------
    # 8. Print summary
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("PATTERN CHANGE ANALYSIS COMPLETE")
    print("=" * 60)

    print(f"\nCompanies analysed: {df['company_id'].nunique()}")
    print(f"Pattern changes found: {len(result)}")

    print(f"\nSaved:")
    print(OUTPUT_FILE)

    # --------------------------------------------------------
    # 9. Display sample
    # --------------------------------------------------------

    if len(result) > 0:

        print("\nFirst 20 pattern changes:")

        print(
            result
            .head(20)
            .to_string(index=False)
        )

    else:

        print(
            "\nNo year-over-year pattern changes found."
        )


if __name__ == "__main__":
    main()