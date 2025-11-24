from .ingestion import read_incoming_sighting_files
from .registry import (
    load_master_registry,
    save_master_registry,
    find_new_units,
    approve_new_units_cli,
    update_master_last_seen,
)
from .analysis import (
    load_historic_sightings,
    append_to_historic_sightings,
    get_this_weeks_sightings,
    get_not_seen_this_week,
)
from .utils import ensure_dirs, export_df

from .dashboard import graph_menu

# ==========================
# PIPELINE OPERATIONS
# ==========================

def run_ingestion_and_update():
    """Ingest new sightings, update registry, append history."""
    print("\n=== UWARS: Ingestion & Registry Update ===\n")

    ensure_dirs()

    # 1. Load existing master
    master = load_master_registry()

    # 2. Load all incoming sighting files
    sightings = read_incoming_sighting_files()
    if sightings.empty:
        print("[INFO] No new sightings found. Nothing to ingest.")
        return

    # 3. Identify new ships
    new_units = find_new_units(sightings, master)

    # 4. Approve new registry entries
    if not new_units.empty:
        master = approve_new_units_cli(new_units, master)

    # 5. Update last-seen time in the registry
    master = update_master_last_seen(master, sightings)

    # 6. Save updated registry
    save_master_registry(master)

    # 7. Append sightings to historic database
    append_to_historic_sightings(sightings)

    print("\n[INFO] Ingestion Completed Successfully.\n")


def run_weekly_reports():
    """Generate this week's sightings and vessels not seen this week."""
    print("\n=== UWARS: Weekly Reports ===\n")

    master = load_master_registry()
    historic = load_historic_sightings()

    # This week's sightings
    this_week = get_this_weeks_sightings(historic)
    print("\n--- This Week's Sightings (Preview) ---")
    print(this_week.head(10))

    # Not seen this week
    not_seen = get_not_seen_this_week(historic, master)
    print("\n--- Not Seen This Week (Preview) ---")
    print(not_seen.head(10))

    # Export both
    export_df(this_week, "this_weeks_sightings")
    export_df(not_seen, "not_seen_this_week")

    print("\n[INFO] Weekly Reports Generated.\n")


# ==========================
# MENU
# ==========================

def main_menu():
    ensure_dirs()
    print("4) Graphs & Dashboard")

    while True:
        print("\n================ UWARS MENU ================")
        print("1) Ingest new sighting CSVs & update registry")
        print("2) Generate weekly reports")
        print("3) Exit")
        choice = input("Select an option (1/2/3): ").strip()
        if choice == "1":
            run_ingestion_and_update()

        elif choice == "2":
            run_weekly_reports()

        elif choice == "3":
            print("Goodbye.")
            break

        elif choice == "4":
            graph_menu()

        else:
            print("Invalid option — try again.")


if __name__ == "__main__":
    main_menu()
2