"""Data check for data/hotels.csv: prints the facts quoted in the analysis plan."""

from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
CSV_FILE = Path(__file__).resolve().parent / "data" / "hotels.csv"
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
COLUMNS_WITH_TEXT_GAPS = ["agent", "company", "country", "children"]
GROUPING_COLUMNS = ["hotel", "deposit_type", "market_segment", "customer_type"]
SMALL_GROUP_LIMIT = 100

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 40)


# ---------------------------------------------------------------------------
# Shared tools
# ---------------------------------------------------------------------------
def read_hotel_data():
    """Load the CSV; the text "NULL" and "NA" are read as missing values."""
    return pd.read_csv(CSV_FILE, low_memory=False)


def summarise_cancellations(frame, column):
    """Count bookings and cancellations, with the rate in %, for each group."""
    summary = frame.groupby(column)["is_canceled"].agg(
        bookings="count", cancelled="sum", rate="mean"
    )
    summary["rate"] = (summary["rate"] * 100).round(2)
    return summary


def format_year_month(code):
    """Turn a number such as 201507 into 'July 2015'."""
    year, month = divmod(code, 100)
    return f"{MONTH_NAMES[month - 1]} {year}"


# ---------------------------------------------------------------------------
# Report sections, in the order they are printed
# ---------------------------------------------------------------------------
def show_layout(bookings):
    """Size of the table and the type of each column."""
    print("=== DATA CHECK: data/hotels.csv ===")
    print("Shape (rows, columns):", bookings.shape)

    print("\nColumn dtypes:")
    print(bookings.dtypes.to_string())


def show_gaps(bookings):
    """Missing values and the placeholder text behind them."""
    print("\nMissing values per column (only columns with any):")
    gap_counts = bookings.isna().sum()
    print(gap_counts[gap_counts > 0].to_string())

    # A second read as plain text keeps the placeholders visible
    raw = pd.read_csv(CSV_FILE, dtype=str, keep_default_na=False)
    print("\nPlaceholders in the raw text:")
    for name in COLUMNS_WITH_TEXT_GAPS:
        null_count = (raw[name] == "NULL").sum()
        na_count = (raw[name] == "NA").sum()
        blank_count = (raw[name] == "").sum()
        print(f"  {name}: 'NULL' = {null_count}, 'NA' = {na_count}, empty = {blank_count}")

    undefined_meals = (bookings["meal"] == "Undefined").sum()
    print("  meal: 'Undefined' =", undefined_meals, "(the data dictionary treats it as SC, no meal)")


def show_repeats_and_dates(bookings):
    """Identical rows and the period the arrivals cover."""
    repeat_count = bookings.duplicated().sum()
    repeat_share = repeat_count / len(bookings)
    print(f"\nDuplicate rows (extra copies of an identical row): {repeat_count} ({repeat_share:.1%})")

    month_numbers = {name: number for number, name in enumerate(MONTH_NAMES, start=1)}
    year_month = bookings["arrival_date_year"] * 100 + bookings["arrival_date_month"].map(month_numbers)
    print(f"Earliest arrival: {format_year_month(year_month.min())} | "
          f"latest arrival: {format_year_month(year_month.max())}")

    per_year = bookings["arrival_date_year"].value_counts().sort_index().to_dict()
    print("Bookings per arrival year:", per_year)


def show_cancellation_rates(bookings):
    """Overall and per-hotel rates, with and without identical rows."""
    total = len(bookings)
    overall_rate = bookings["is_canceled"].mean()
    print(f"\nOverall cancellation rate: {overall_rate:.2%} of {total} bookings "
          f"({bookings['is_canceled'].sum()} cancelled)")
    print("\nCancellation rate per hotel (rate in %):")
    print(summarise_cancellations(bookings, "hotel").to_string())

    distinct = bookings.drop_duplicates()
    print("\nHeadline rate with and without duplicate rows:")
    print(f"  with duplicates:    {overall_rate:.2%} (n = {total})")
    print(f"  without duplicates: {distinct['is_canceled'].mean():.2%} (n = {len(distinct)})")
    distinct_by_hotel = summarise_cancellations(distinct, "hotel")
    print(distinct_by_hotel.add_suffix("_no_dup").to_string())

    print("Duplicate copies by market_segment (share):")
    segment_share = bookings.loc[bookings.duplicated(), "market_segment"].value_counts(normalize=True)
    print(segment_share.round(3).head(3).to_string())
    group_share = segment_share[["Groups", "Offline TA/TO"]].sum()
    print(f"Groups plus Offline TA/TO: {group_share:.1%} of the copies")


def show_leakage(bookings):
    """Columns that give away the outcome."""
    print("\nColumns that record the outcome (leakage check):")
    print(pd.crosstab(bookings["reservation_status"], bookings["is_canceled"]).to_string())

    has_parking = bookings["required_car_parking_spaces"] > 0
    print(f"Bookings with a parking space: {has_parking.sum()}, "
          f"cancelled: {bookings.loc[has_parking, 'is_canceled'].sum()}")

    room_changed = bookings["assigned_room_type"] != bookings["reserved_room_type"]
    changed_rate = bookings.loc[room_changed, "is_canceled"].mean()
    same_rate = bookings.loc[~room_changed, "is_canceled"].mean()
    print(f"Assigned room differs from reserved: rate {changed_rate:.2%} (n = {room_changed.sum()}) "
          f"| same room: {same_rate:.2%} (n = {(~room_changed).sum()})")


def show_small_groups(bookings):
    """Deposit type sizes and any group too small to interpret."""
    print("\nBookings per deposit_type:", bookings["deposit_type"].value_counts().to_dict())
    print(f"Groups with fewer than {SMALL_GROUP_LIMIT} bookings (flagged, not interpreted):")
    for name in GROUPING_COLUMNS:
        sizes = bookings[name].value_counts()
        small = sizes[sizes < SMALL_GROUP_LIMIT].to_dict()
        print(f"  {name}: {small or 'none'}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def run_data_check():
    bookings = read_hotel_data()
    for section in (
        show_layout,
        show_gaps,
        show_repeats_and_dates,
        show_cancellation_rates,
        show_leakage,
        show_small_groups,
    ):
        section(bookings)


if __name__ == "__main__":
    run_data_check()
