import pandas as pd

from .utils import (
    MASTER_REGISTRY_PATH,
    MASTER_NAME_COL,
    MASTER_DATE_COL,
    SIGHT_NAME_COL,
    SIGHT_DATE_COL,
    DATE_FORMAT,
    normalize_name,
    safe_to_datetime,
    ensure_dirs,
)


# ==========================
# LOAD / SAVE MASTER REGISTRY
# ==========================

def load_master_registry() -> pd.DataFrame:
    """Load registry or create new empty one."""
    ensure_dirs()

    if MASTER_REGISTRY_PATH.exists():
        df = pd.read_csv(MASTER_REGISTRY_PATH)

        if MASTER_NAME_COL not in df.columns:
            raise ValueError(
                f"Master registry missing required column '{MASTER_NAME_COL}' "
                f"Found: {df.columns.tolist()}"
            )

        return df

    # Create empty registry
    print(f"[INFO] No master_registry.csv found. Creating new file.")
    return pd.DataFrame(columns=[MASTER_NAME_COL])


def save_master_registry(df: pd.DataFrame):
    """Save registry without helper columns."""
    helper_cols = [c for c in df.columns if c.endswith("_clean")]
    df = df.drop(columns=helper_cols, errors="ignore")
    df.to_csv(MASTER_REGISTRY_PATH, index=False)
    print(f"[INFO] Saved master registry → {MASTER_REGISTRY_PATH}")


# ==========================
# NEW UNIT DETECTION
# ==========================

def find_new_units(sightings: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """
    Return rows in sightings whose 'name_clean' does not appear in master.
    """
    if sightings.empty:
        return pd.DataFrame()

    master_clean_set = (
        set(normalize_name(master[MASTER_NAME_COL])) if not master.empty else set()
    )

    new_mask = ~sightings["name_clean"].isin(master_clean_set)
    new_units = sightings.loc[new_mask].drop_duplicates(subset=["name_clean"])

    print(f"[INFO] Found {len(new_units)} new units not in registry.")
    return new_units


# ==========================
# APPROVAL WORKFLOW
# ==========================

def approve_new_units_cli(new_units: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """
    CLI loop asking the user whether to add a new ship to the registry.
    """
    if new_units.empty:
        return master

    master = master.copy()

    print("\n[INFO] Approval required for new units.")
    print("Options:  A = Approve  |  S = Skip  |  Q = Quit\n")

    display_cols = []
    for c in [SIGHT_NAME_COL, "mmsi", "SourceFile", SIGHT_DATE_COL]:
        if c in new_units.columns:
            display_cols.append(c)

    for _, row in new_units.iterrows():

        print("------------------------------------------------")
        for col in display_cols:
            print(f"{col}: {row.get(col, '')}")

        choice = input("Add this unit to the registry? (A/S/Q): ").strip().lower()

        if choice == "q":
            print("[INFO] Approval stopped by user.")
            break

        elif choice == "a":
            # Build registry row
            new_entry = {}

            # Name
            new_entry[MASTER_NAME_COL] = row[SIGHT_NAME_COL]

            # If master has MMSI column and sighting provides mmsi, map it
            if "MMSI" in master.columns and "mmsi" in row.index:
                new_entry["MMSI"] = row["mmsi"]

            # Position Date = obs_time (latest sighting)
            if SIGHT_DATE_COL in row:
                dt = safe_to_datetime(pd.Series([row[SIGHT_DATE_COL]])).iloc[0]
                if pd.notna(dt):
                    new_entry[MASTER_DATE_COL] = dt.strftime(DATE_FORMAT)

            # Ensure all master columns exist
            for col in master.columns:
                if col not in new_entry:
                    new_entry[col] = None

            master = pd.concat([master, pd.DataFrame([new_entry])], ignore_index=True)
            print("[INFO] Added to registry.")

        elif choice == "s":
            print("[INFO] Skipped.")
        else:
            print("[WARNING] Invalid option. Skipping.")

    return master


# ==========================
# UPDATE MASTER LAST SEEN DATE
# ==========================

def update_master_last_seen(master: pd.DataFrame, sightings: pd.DataFrame) -> pd.DataFrame:
    """
    Updates Position Date in registry with the **latest** obs_time
    from the sightings dataset.
    """
    if master.empty or sightings.empty:
        return master

    master = master.copy()
    master["name_clean"] = normalize_name(master[MASTER_NAME_COL])

    sightings = sightings.copy()
    sightings["name_clean"] = sightings["name_clean"]
    sightings[SIGHT_DATE_COL] = safe_to_datetime(sightings[SIGHT_DATE_COL])

    # latest sighting per ship
    latest = (
        sightings.dropna(subset=[SIGHT_DATE_COL])
        .groupby("name_clean")[SIGHT_DATE_COL]
        .max()
        .reset_index()
    )

    print(f"[INFO] Updating last-seen date for {len(latest)} ships.")

    latest_map = dict(zip(latest["name_clean"], latest[SIGHT_DATE_COL]))

    def update_date(row):
        key = row["name_clean"]
        if key in latest_map:
            dt = latest_map[key]
            if pd.notna(dt):
                return dt.strftime(DATE_FORMAT)
        return row.get(MASTER_DATE_COL, None)

    master[MASTER_DATE_COL] = master.apply(update_date, axis=1)

    return master
