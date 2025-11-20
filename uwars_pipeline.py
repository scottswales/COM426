#!/usr/bin/env python3
"""
UWARS – Unseen Warship Alert and Reporting System

Automates:
- Loading master warship registry and recent sightings
- Validating and cleaning data
- Detecting unseen vessels based on a time-gap threshold
- Exporting alerts, KPIs, dashboard, and run logs
- Writing data to a SQLite database

Designed for COM426 portfolio & NDOC-style workflows.
"""

import argparse
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Tuple

import matplotlib.pyplot as plt
import pandas as pd
import sqlite3

# ----------------------------
# CONFIGURATION
# ----------------------------

DEFAULT_MASTER_PATH = "../data/master_registry.csv"
DEFAULT_SIGHTINGS_PATH = "../data/sightings_clean.csv"   # UPDATED
DEFAULT_OUTPUT_DIR = "outputs"
DEFAULT_DB_PATH = "uwars.db"
DEFAULT_THRESHOLD_HOURS = 24

# ----------------------------
# UTILITY FUNCTIONS
# ----------------------------

def setup_logging(output_dir: Path) -> None:
    log_dir = output_dir / "run_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "uwars_debug.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()
        ]
    )

def ensure_output_subdirs(output_dir: Path) -> None:
    for sub in ["alerts", "kpi", "dashboard", "run_logs"]:
        (output_dir / sub).mkdir(parents=True, exist_ok=True)

def parse_datetime_series(series: pd.Series, format_str: str) -> pd.Series:
    return pd.to_datetime(series, format=format_str, errors="coerce")

# ----------------------------
# DATA LOADING
# ----------------------------

def load_master_registry(path: Path) -> pd.DataFrame:
    logging.info(f"Loading master registry from {path}")
    df = pd.read_csv(path)

    rename_map = {
        "IMO Number": "imo_number",
        "Economic Benefit": "economic_benefit",
        "Flag": "flag",
        "MMSI": "mmsi",
        "Name": "name",
        "Vessel Type": "vessel_type",
        "Position Date": "position_date",
        "Latitude": "latitude",
        "Longitude": "longitude",
    }
    df = df.rename(columns=rename_map)

    df["position_date"] = parse_datetime_series(df["position_date"], "%d/%m/%Y %H:%M")

    df["mmsi"] = df["mmsi"].astype("Int64").astype("string")

    initial_count = len(df)
    df = df.dropna(subset=["position_date"])
    dropped = initial_count - len(df)
    if dropped > 0:
        logging.warning(f"Dropped {dropped} rows with missing Position Date in master registry.")

    return df

def load_sightings(path: Path) -> pd.DataFrame:
    logging.info(f"Loading sightings from {path}")
    df = pd.read_csv(path)

    rename_map = {
        "MMSI": "mmsi",
        "Name": "name",
        "ObsTime": "obs_time",
    }
    df = df.rename(columns=rename_map)

    df["obs_time"] = parse_datetime_series(df["obs_time"], "%d/%m/%Y %H:%M")
    df["mmsi"] = df["mmsi"].astype("Int64").astype("string")

    initial_count = len(df)
    df = df.dropna(subset=["obs_time"])
    if len(df) < initial_count:
        logging.warning(f"Dropped {initial_count - len(df)} rows with invalid ObsTime in sightings.")

    return df

# ----------------------------
# VALIDATION
# ----------------------------

def validate_data(master: pd.DataFrame, sightings: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    logging.info("Validating data quality...")

    dup_master = master[master.duplicated(subset=["mmsi"], keep=False) & master["mmsi"].notna()]
    if not dup_master.empty:
        logging.warning(f"Found {dup_master['mmsi'].nunique()} MMSIs duplicated in master registry.")

    dup_sight = sightings[sightings.duplicated(subset=["mmsi"], keep=False) & sightings["mmsi"].notna()]
    if not dup_sight.empty:
        logging.info("Multiple sightings for some MMSIs – will use latest ObsTime per vessel.")

    missing_mmsi_master = master["mmsi"].isna().sum()
    missing_mmsi_sight = sightings["mmsi"].isna().sum()
    if missing_mmsi_master:
        logging.warning(f"{missing_mmsi_master} rows in master missing MMSI – these will be excluded.")
    if missing_mmsi_sight:
        logging.warning(f"{missing_mmsi_sight} rows in sightings missing MMSI – ignored.")

    master_valid = master[master["mmsi"].notna()].copy()
    sightings_valid = sightings[sightings["mmsi"].notna()].copy()

    return master_valid, sightings_valid
def write_to_sqlite(db_path: Path, master: pd.DataFrame, sightings: pd.DataFrame, alerts: pd.DataFrame) -> None:
    """Persist master, sightings, and alerts tables into SQLite."""
    logging.info(f"Writing data to SQLite database at {db_path}")
    conn = sqlite3.connect(db_path)

    # Use standard table names
    master.to_sql("MasterList", conn, if_exists="replace", index=False)
    sightings.to_sql("Sightings", conn, if_exists="replace", index=False)
    alerts.to_sql("Alerts", conn, if_exists="replace", index=False)

    conn.close()
# ----------------------------
# DETECTION
# ----------------------------

def detect_unseen_vessels(master, sightings, threshold_hours):
    logging.info(f"Detecting unseen vessels using threshold {threshold_hours}h")

    latest_obs = (
        sightings.sort_values("obs_time")
        .groupby("mmsi", as_index=False)["obs_time"]
        .max()
        .rename(columns={"obs_time": "latest_obs_time"})
    )

    merged = master.merge(latest_obs, on="mmsi", how="left")

    merged["hours_since_last_obs"] = (
        (merged["position_date"] - merged["latest_obs_time"])
        .dt.total_seconds() / 3600
    )

    merged["unseen"] = merged["latest_obs_time"].isna() | (
        merged["hours_since_last_obs"] > threshold_hours
    )

    merged["days_since_last_obs"] = merged["hours_since_last_obs"] / 24

    return merged

# ----------------------------
# KPIS / OUTPUT
# ----------------------------

def compute_kpis(merged, threshold_hours):
    total_vessels = len(merged)
    unseen_vessels = int(merged["unseen"].sum())
    seen_vessels = total_vessels - unseen_vessels
    unseen_pct = round(unseen_vessels / total_vessels * 100, 2) if total_vessels else 0

    kpis = {
        "run_timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "threshold_hours": threshold_hours,
        "total_vessels": total_vessels,
        "unseen_vessels": unseen_vessels,
        "seen_vessels": seen_vessels,
        "unseen_percentage": unseen_pct,
    }

    logging.info(f"KPI summary: {kpis}")
    return kpis

def save_alerts_csv(merged, output_dir):
    alerts = merged[merged["unseen"]].copy()

    cols = [
        "imo_number", "mmsi", "name", "vessel_type", "flag", "economic_benefit",
        "position_date", "latest_obs_time", "hours_since_last_obs",
        "days_since_last_obs", "latitude", "longitude"
    ]
    alerts = alerts[cols]

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    alerts_path = output_dir / "alerts" / f"uwars_alerts_{timestamp}.csv"
    alerts.to_csv(alerts_path, index=False)
    logging.info(f"Saved alerts CSV to {alerts_path}")
    return alerts_path

def save_kpis_json(kpis, output_dir):
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    kpi_path = output_dir / "kpi" / f"uwars_kpi_{timestamp}.json"
    with open(kpi_path, "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=4)
    logging.info(f"Saved KPI JSON to {kpi_path}")
    return kpi_path

def save_dashboard_png(merged, output_dir):
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    dashboard_path = output_dir / "dashboard" / f"uwars_dashboard_{timestamp}.png"

    flag_counts = (
        merged.groupby(["flag", "unseen"])["imo_number"]
        .count()
        .unstack(fill_value=0)
        .rename(columns={False: "Seen", True: "Unseen"})
        .sort_values("Unseen", ascending=False)
        .head(10)
    )

    plt.figure(figsize=(10, 6))
    flag_counts[["Seen", "Unseen"]].plot(kind="bar", stacked=True)
    plt.title("UWARS – Seen vs Unseen Vessels by Flag (Top 10 Flags)")
    plt.xlabel("Flag")
    plt.ylabel("Number of Vessels")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(dashboard_path)
    plt.close()

    logging.info(f"Saved dashboard PNG to {dashboard_path}")
    return dashboard_path

def append_run_log(output_dir, kpis, threshold_hours, alerts, kpi, dashboard):
    log_path = output_dir / "run_logs" / "uwars_run_log.csv"
    record = {
        "run_timestamp": kpis["run_timestamp"],
        "threshold_hours": threshold_hours,
        "total_vessels": kpis["total_vessels"],
        "unseen_vessels": kpis["unseen_vessels"],
        "seen_vessels": kpis["seen_vessels"],
        "unseen_percentage": kpis["unseen_percentage"],
        "alerts_path": str(alerts),
        "kpi_path": str(kpi),
        "dashboard_path": str(dashboard),
    }

    df_record = pd.DataFrame([record])
    if log_path.exists():
        df_record.to_csv(log_path, mode="a", header=False, index=False)
    else:
        df_record.to_csv(log_path, mode="w", header=True, index=False)

    logging.info(f"Appended run log entry to {log_path}")

# ----------------------------
# MAIN PIPELINE
# ----------------------------

def run_uwars(master_path, sightings_path, output_dir, db_path, threshold_hours):
    ensure_output_subdirs(output_dir)
    setup_logging(output_dir)

    logging.info("=== UWARS pipeline starting ===")
    logging.info(f"Master path: {master_path}")
    logging.info(f"Sightings path: {sightings_path}")

    master_raw = load_master_registry(master_path)
    sightings_raw = load_sightings(sightings_path)

    master, sightings = validate_data(master_raw, sightings_raw)

    merged = detect_unseen_vessels(master, sightings, threshold_hours)

    kpis = compute_kpis(merged, threshold_hours)

    alerts = save_alerts_csv(merged, output_dir)
    kpi = save_kpis_json(kpis, output_dir)
    dashboard = save_dashboard_png(merged, output_dir)
    append_run_log(output_dir, kpis, threshold_hours, alerts, kpi, dashboard)

    unseen = merged[merged["unseen"]]
    write_to_sqlite(db_path, master, sightings, unseen)

    logging.info("=== UWARS pipeline complete ===")

def parse_args():
    parser = argparse.ArgumentParser(description="UWARS – Unseen Warship Alert ")
    parser.add_argument("--master", type=str, default=DEFAULT_MASTER_PATH)
    parser.add_argument("--sightings", type=str, default=DEFAULT_SIGHTINGS_PATH)
    parser.add_argument("--output-dir", type=str, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--db-path", type=str, default=DEFAULT_DB_PATH)
    parser.add_argument("--threshold-hours", type=int, default=DEFAULT_THRESHOLD_HOURS)
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    run_uwars(
        master_path=Path(args.master),
        sightings_path=Path(args.sightings),
        output_dir=Path(args.output_dir),
        db_path=Path(args.db_path),
        threshold_hours=args.threshold_hours,
    )
