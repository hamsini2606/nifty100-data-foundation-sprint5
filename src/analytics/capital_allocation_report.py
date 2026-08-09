from pathlib import Path
import pandas as pd


INPUT_FILE = Path("output/capital_allocation.csv")
OUTPUT_DIR = Path("output")

DISTRIBUTION_FILE = OUTPUT_DIR / "capital_allocation_distribution.csv"
CHANGES_FILE = OUTPUT_DIR / "pattern_changes.csv"


def load_data():
    print("\n==============================")
    print("   CAPITAL ALLOCATION REPORT")
    print("==============================")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing file: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "company_id",
        "year",
        "cfo_sign",
        "cfi_sign",
        "cff_sign",
        "pattern_label",
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    print("Rows:", len(df))
    print(
        "Companies:",
        df["company_id"].nunique()
    )

    return df


def clean_data(df):

    df = df.copy()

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

    # Convert year into a sortable date where possible.
    # Example: Mar-23 -> 2023
    df["year_date"] = pd.to_datetime(
        df["year"],
        errors="coerce"
    )

    # Some datasets use Mar-13, Mar-14 etc.
    # If normal parsing fails, extract the year.
    missing_date = df["year_date"].isna()

    extracted_year = (
        df.loc[missing_date, "year"]
        .str.extract(r"(\d{2,4})")[0]
    )

    extracted_year = pd.to_numeric(
        extracted_year,
        errors="coerce"
    )

    # Convert 2-digit years to 2000+.
    extracted_year = extracted_year.apply(
        lambda x: 2000 + x
        if pd.notna(x) and x < 100
        else x
    )

    df.loc[
        missing_date,
        "sort_year"
    ] = extracted_year

    df.loc[
        ~missing_date,
        "sort_year"
    ] = df.loc[
        ~missing_date,
        "year_date"
    ].dt.year

    return df


def generate_distribution(df):

    print("\n--------------------------------")
    print("CAPITAL ALLOCATION DISTRIBUTION")
    print("--------------------------------")

    # Latest year available for each company
    latest_rows = (
        df.sort_values(
            ["company_id", "sort_year"]
        )
        .groupby(
            "company_id",
            as_index=False
        )
        .tail(1)
    )

    distribution = (
        latest_rows[
            "pattern_label"
        ]
        .value_counts()
        .rename_axis("pattern_label")
        .reset_index(name="company_count")
    )

    distribution["percentage"] = (
        distribution["company_count"]
        / len(latest_rows)
        * 100
    ).round(2)

    distribution = distribution.sort_values(
        "company_count",
        ascending=False
    )

    distribution.to_csv(
        DISTRIBUTION_FILE,
        index=False
    )

    print(
        distribution.to_string(index=False)
    )

    print(
        "\nSaved:",
        DISTRIBUTION_FILE
    )

    return distribution


def generate_pattern_changes(df):

    print("\n--------------------------------")
    print("YEAR-OVER-YEAR PATTERN CHANGES")
    print("--------------------------------")

    # Sort chronologically for every company.
    df = df.sort_values(
        ["company_id", "sort_year"]
    ).copy()

    # Previous year's pattern
    df["previous_pattern"] = (
        df.groupby("company_id")[
            "pattern_label"
        ].shift(1)
    )

    # Previous year
    df["previous_year"] = (
        df.groupby("company_id")[
            "year"
        ].shift(1)
    )

    # Keep only actual pattern changes
    changes = df[
        df["previous_pattern"].notna()
        &
        (
            df["pattern_label"]
            !=
            df["previous_pattern"]
        )
    ].copy()

    changes = changes[
        [
            "company_id",
            "previous_year",
            "year",
            "previous_pattern",
            "pattern_label",
        ]
    ]

    changes.columns = [
        "company_id",
        "previous_year",
        "current_year",
        "previous_pattern",
        "current_pattern",
    ]

    changes["change"] = (
        changes["previous_pattern"]
        + " -> "
        + changes["current_pattern"]
    )

    changes = changes.sort_values(
        [
            "company_id",
            "current_year"
        ]
    )

    changes.to_csv(
        CHANGES_FILE,
        index=False
    )

    print(
        "Pattern changes:",
        len(changes)
    )

    print(
        changes.head(20).to_string(
            index=False
        )
    )

    print(
        "\nSaved:",
        CHANGES_FILE
    )

    return changes


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    df = load_data()

    df = clean_data(df)

    distribution = generate_distribution(df)

    changes = generate_pattern_changes(df)

    print("\n==============================")
    print("DAY 32 COMPLETED")
    print("==============================")

    print(
        "Distribution file:",
        DISTRIBUTION_FILE
    )

    print(
        "Pattern changes file:",
        CHANGES_FILE
    )

    print(
        "Latest-year companies:",
        distribution["company_count"].sum()
    )

    print(
        "Total pattern changes:",
        len(changes)
    )


if __name__ == "__main__":
    main()