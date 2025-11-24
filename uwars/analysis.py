import pandas as pd
from datetime import timedelta

from .utils import (
    HISTORIC_SIGHTINGS_PATH,
    MASTER_NAME_COL,
    SIGHT_NAME_COL,
    SIGHT_DATE_COL,
    normalize_name,
    safe_to_datetime,
)


# ==========================
# LOAD / APPEND HISTORIC SIGHTINGS
# ==========================

def load_historic_sightings() -> pd.DataFrame:
    """Load the historic sightings store, normalising date + name."""
    if not HISTORIC_SIGHTINGS_PATH.exists():
        print("[INFO] No historic_sightings.csv found — starting fresh.")
        return pd.DataFrame()

    df = pd.read_csv(HISTORIC_SIGHTINGS_PATH)

    # Normalise timestamp
    if SIGHT_DATE_COL in df.columns:
        df[SIGHT_DATE_COL] = safe_to_datetime(df[SIGHT_DATE_COL])

    # Normalise name
    if "name_clean" in df.columns:
        df["name_clean"] = normalize_name(df["name_clean"])
    elif SIGHT_NAME_COL in df.columns:
        df["name_clean"] = normalize_name(df[SIGHT_NAME_COL])
    else:
        print("[WARNING] Historic file has no name column — returning empty.")
        return pd.DataFrame()

    return df


def append_to_historic_sightings(new_sightings: pd.DataFrame):
    """Append new records to the historic sightings CSV."""
    if new_sightings.empty:
        print("[INFO] No new sightings to add to historic file.")
        return

    df = new_sightings.copy()

    # Normalise fields
    df[SIGHT_DATE_COL] = safe_to_datetime(df[SIGHT_DATE_COL])
    if "name_clean" not in df.columns:
        df["name_clean"] = normalize_name(df[SIGHT_NAME_COL])

    file_exists = HISTORIC_SIGHTINGS_PATH.exists()

    df.to_csv(
        HISTORIC_SIGHTINGS_PATH,
        mode="a",
        header=not file_exists,
        index=False
    )

    print(f"[INFO] Appended {len(df)} records → {HISTORIC_SIGHTINGS_PATH}")


# ==========================
# WEEKLY ANALYTICS
# ==========================

def get_this_weeks_sightings(historic: pd.DataFrame) -> pd.DataFrame:
    """Return all sightings within the last 7 days."""
    if historic.empty or SIGHT_DATE_COL not in historic.columns:
        print("[INFO] No valid historic data for weekly sightings.")
        return pd.DataFrame()

    df = historic.copy()
    df[SIGHT_DATE_COL] = safe_to_datetime(df[SIGHT_DATE_COL])

    cutoff = pd.Timestamp.now() - timedelta(days=7)
    mask = df[SIGHT_DATE_COL] >= cutoff

    this_week = df.loc[mask].sort_values(SIGHT_DATE_COL, ascending=False)

    print(f"[INFO] Found {len(this_week)} sightings in the last 7 days.")
    return this_week


def get_not_seen_this_week(historic: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """Return registry vessels with no sightings in last 7 days."""
    if master.empty:
        print("[INFO] Master registry is empty — returning empty result.")
        return pd.DataFrame(columns=[MASTER_NAME_COL, "Status"])

    master = master.copy()
    master["name_clean"] = normalize_name(master[MASTER_NAME_COL])

    # If no historic data exists, all vessels are "not seen"
    if historic.empty:
        print("[INFO] No historic data — all vessels are unseen this week.")
        df = master[[MASTER_NAME_COL]].copy()
        df["Status"] = "Not seen this week (no historic data)"
        return df

    historic = historic.copy()

    if "name_clean" not in historic.columns:
        if SIGHT_NAME_COL in historic.columns:
            historic["name_clean"] = normalize_name(historic[SIGHT_NAME_COL])
        else:
            print("[WARNING] Historic data missing name column — returning all as unseen.")
            df = master[[MASTER_NAME_COL]].copy()
            df["Status"] = "Not seen this week (invalid historic data)"
            return df

    historic[SIGHT_DATE_COL] = safe_to_datetime(historic[SIGHT_DATE_COL])

    # Get cutoff date (7 days)
    cutoff = pd.Timestamp.now() - timedelta(days=7)

    # Sightings within the last week
    this_week = historic.loc[historic[SIGHT_DATE_COL] >= cutoff]

    # All units seen this week
    seen_names = set(this_week["name_clean"].dropna())

    # Vessels not seen this week
    mask_not_seen = ~master["name_clean"].isin(seen_names)
    not_seen = master.loc[mask_not_seen, [MASTER_NAME_COL]].copy()
    not_seen["Status"] = "Not seen this week"

    print(f"[INFO] {len(not_seen)} vessels not seen this week.")
    return not_seen
