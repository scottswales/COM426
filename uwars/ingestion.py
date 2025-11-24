import pandas as pd
from pathlib import Path

from .utils import (
    INCOMING_DIR,
    SIGHT_NAME_COL,
    SIGHT_DATE_COL,
    normalize_name,
    safe_to_datetime,
    ensure_dirs
)


def read_incoming_sighting_files() -> pd.DataFrame:
    """
    Read all CSV files in /data/incoming and combine them into one dataframe.
    Normalises:
      - name → name_clean
      - obs_time → datetime
    """
    ensure_dirs()

    files = list(INCOMING_DIR.glob("*.csv"))
    if not files:
        print(f"[INFO] No CSV files found in {INCOMING_DIR}")
        return pd.DataFrame()

    dfs = []

    for f in files:
        try:
            print(f"[INFO] Reading {f}")
            df = pd.read_csv(f)
            df["SourceFile"] = f.name

            # Validate required fields
            if SIGHT_NAME_COL not in df.columns:
                print(f"[WARNING] Skipping {f}: Missing '{SIGHT_NAME_COL}' column")
                continue

            if SIGHT_DATE_COL not in df.columns:
                print(f"[WARNING] Skipping {f}: Missing '{SIGHT_DATE_COL}' column")
                continue

            # Normalise name + time
            df["name_clean"] = normalize_name(df[SIGHT_NAME_COL])
            df[SIGHT_DATE_COL] = safe_to_datetime(df[SIGHT_DATE_COL])

            # Discard blank names
            df = df[df["name_clean"] != ""]

            dfs.append(df)

        except Exception as e:
            print(f"[WARNING] Failed to read {f}: {e}")

    if not dfs:
        print("[WARNING] No valid sighting files processed.")
        return pd.DataFrame()

    combined = pd.concat(dfs, ignore_index=True)
    print(f"[INFO] Loaded {len(combined)} sighting rows from {len(files)} file(s).")

    return combined
