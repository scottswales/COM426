import pandas as pd
import matplotlib.pyplot as plt
from datetime import timedelta

from .utils import HISTORIC_SIGHTINGS_PATH, SIGHT_DATE_COL, SIGHT_NAME_COL, normalize_name, safe_to_datetime


def load_historic_for_graphs():
    """Load historic sightings with clean timestamp + name."""
    if not HISTORIC_SIGHTINGS_PATH.exists():
        print("[INFO] No historic sighting file — no graphs to show.")
        return pd.DataFrame()

    df = pd.read_csv(HISTORIC_SIGHTINGS_PATH)

    if SIGHT_DATE_COL in df.columns:
        df[SIGHT_DATE_COL] = safe_to_datetime(df[SIGHT_DATE_COL])
    else:
        print("[ERROR] Historic file missing timestamp column.")
        return pd.DataFrame()

    if SIGHT_NAME_COL in df.columns:
        df["name_clean"] = normalize_name(df[SIGHT_NAME_COL])
    else:
        print("[ERROR] Historic file missing name column.")
        return pd.DataFrame()

    return df


# ==========================
# GRAPH 1: Sightings per day
# ==========================

def sightings_over_time():
    df = load_historic_for_graphs()
    if df.empty:
        return

    # Group by date
    df["date"] = df[SIGHT_DATE_COL].dt.date
    daily_counts = df.groupby("date").size()

    plt.figure(figsize=(10, 5))
    plt.plot(daily_counts.index, daily_counts.values, marker="o")
    plt.title("Sightings Over Time")
    plt.xlabel("Date")
    plt.ylabel("Number of Sightings")
    plt.grid(True)
    plt.tight_layout()
    plt.show()


# ==========================
# GRAPH 2: Top units this week
# ==========================

def top_units_this_week():
    df = load_historic_for_graphs()
    if df.empty:
        return

    cutoff = pd.Timestamp.now() - timedelta(days=7)
    this_week = df[df[SIGHT_DATE_COL] >= cutoff]

    if this_week.empty:
        print("[INFO] No sightings this week to graph.")
        return

    top_counts = (
        this_week.groupby("name_clean").size()
        .sort_values(ascending=False)
        .head(10)
    )

    plt.figure(figsize=(10, 5))
    top_counts.plot(kind="bar")
    plt.title("Top 10 Most Seen Vessels This Week")
    plt.xlabel("Vessel")
    plt.ylabel("Sightings")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.show()


# ==========================
# MENU ENTRY POINT
# ==========================

def graph_menu():
    print("\n=== UWARS Graphs ===")
    print("1) Sightings over time")
    print("2) Top units this week")
    print("3) Exit graphs")

    choice = input("Select option: ").strip()

    if choice == "1":
        sightings_over_time()
    elif choice == "2":
        top_units_this_week()
    else:
        print("Returning to UWARS main menu.")
