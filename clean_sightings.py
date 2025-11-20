import pandas as pd

INPUT_PATH = "../data/sightings.csv"
OUTPUT_PATH = "../data/sightings_clean.csv"

def clean_sightings_file():
    print("=== Cleaning sightings.csv ===")

    # Read with BOM handling
    with open(INPUT_PATH, "r", encoding="utf-8-sig") as f:
        df = pd.read_csv(f)

    # Normalise column names
    df.columns = (
        df.columns.str.strip()
            .str.replace("\ufeff", "", regex=False)
            .str.replace(" ", "_")
            .str.lower()
    )

    # Ensure correct naming for UWARS (ObsTime → obs_time)
    df = df.rename(columns={"obstime": "obs_time"})

    # Ensure expected columns exist
    expected = ["mmsi", "name", "obs_time"]
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"Missing expected columns: {missing}")

    # Clean MMSI
    df["mmsi"] = df["mmsi"].astype(str).str.replace(".0", "", regex=False)
    df["mmsi"] = df["mmsi"].str.strip()
    df.loc[df["mmsi"].isin(["nan", "None", ""]), "mmsi"] = ""

    # Clean vessel names
    df["name"] = df["name"].astype(str).str.strip()

    # Parse ObsTime cleanly
    df["obs_time"] = pd.to_datetime(df["obs_time"], format="%d/%m/%Y %H:%M", errors="coerce")

    # Drop rows that still fail date parsing
    df = df.dropna(subset=["obs_time"])

    # Sort chronologically
    df = df.sort_values(by="obs_time")

    # Reformat ObsTime back to string for UWARS
    df["obs_time"] = df["obs_time"].dt.strftime("%d/%m/%Y %H:%M")

    # Save clean version
    df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

    print(f"Cleaned file saved to: {OUTPUT_PATH}")
    print(f"Rows cleaned: {len(df)}")


if __name__ == "__main__":
    clean_sightings_file()
