from pathlib import Path
import pandas as pd


# ==========================
# CONFIG
# ==========================

DATA_DIR = Path("data")
INCOMING_DIR = DATA_DIR / "incoming"
OUTPUT_DIR = DATA_DIR / "outputs"
MASTER_REGISTRY_PATH = DATA_DIR / "master_registry.csv"
HISTORIC_SIGHTINGS_PATH = DATA_DIR / "historic_sightings.csv"

MASTER_NAME_COL = "Name"
SIGHT_NAME_COL = "name"
MASTER_DATE_COL = "Position Date"
SIGHT_DATE_COL = "obs_time"

DATE_FORMAT = "%d/%m/%Y %H:%M"     # example: "15/08/2025 20:58"


# ==========================
# DIRECTORY MANAGEMENT
# ==========================

def ensure_dirs():
    """Ensure all required directories exist."""
    DATA_DIR.mkdir(exist_ok=True)
    INCOMING_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)


# ==========================
# NORMALISATION HELPERS
# ==========================

def normalize_name(series: pd.Series) -> pd.Series:
    """Normalise name field for matching (lowercase, trimmed)."""
    return series.astype(str).str.strip().str.lower()


def safe_to_datetime(series: pd.Series, fmt: str | None = None) -> pd.Series:
    """Convert date strings to datetime, safely."""
    if fmt:
        return pd.to_datetime(series, format=fmt, errors="coerce")
    return pd.to_datetime(series, errors="coerce")


# ==========================
# CSV EXPORT
# ==========================

from datetime import datetime

def export_df(df: pd.DataFrame, base_name: str):
    """Save dataframe as both CSV and XLSX into /data/outputs."""
    if df.empty:
        print(f"[INFO] Nothing to export for {base_name}.")
        return

    ensure_dirs()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = OUTPUT_DIR / f"{base_name}_{timestamp}.csv"
    xlsx_path = OUTPUT_DIR / f"{base_name}_{timestamp}.xlsx"

    df.to_csv(csv_path, index=False)
    df.to_excel(xlsx_path, index=False)

    print(f"[INFO] Exported CSV:  {csv_path}")
    print(f"[INFO] Exported Excel: {xlsx_path}")
