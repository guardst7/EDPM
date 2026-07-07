#!/usr/bin/env python3
"""
EDPM - Engine Database Performance Monitor
CLI script to manually clear collected telemetry metrics and expensive queries data from the SQLite database.
This is useful for clearing out mock/simulated data before connecting to live databases.
"""

import os
import sys
import sqlite3
import argparse
from pathlib import Path

# Adjust python path to allow importing backend modules
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))

# If not running in a virtual environment, attempt to re-run using the project's venv python interpreter
if sys.base_prefix == sys.prefix:
    for venv_name in ("venv", ".venv"):
        venv_python = ROOT_DIR / venv_name / "bin" / "python3"
        if not venv_python.exists():
            venv_python = ROOT_DIR / venv_name / "bin" / "python"
        if venv_python.exists():
            os.execv(str(venv_python), [str(venv_python)] + sys.argv)

from backend.app.core.database import DB_PATH

def clear_collected_data(force: bool = False) -> bool:
    """
    Clears all rows from the telemetry metrics and expensive queries tables.
    Returns True if data was successfully cleared, False otherwise.
    """
    if not os.path.exists(DB_PATH):
        print(f"[INFO] Database file does not exist at: {DB_PATH}")
        print("[INFO] Nothing to clear. A new database will be created when the application starts.")
        return True

    print(f"[INFO] Target database: {DB_PATH}")
    
    # Connect to the database to inspect and delete
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if tables exist and count rows
        metrics_count = 0
        queries_count = 0
        
        try:
            cursor.execute("SELECT COUNT(*) FROM engine_metrics;")
            metrics_count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            # Table might not exist yet
            pass
            
        try:
            cursor.execute("SELECT COUNT(*) FROM expensive_queries;")
            queries_count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            # Table might not exist yet
            pass

        if metrics_count == 0 and queries_count == 0:
            print("[INFO] Database is already empty (0 metrics, 0 expensive queries).")
            conn.close()
            return True

        print(f"[WARN] Found {metrics_count} metric entries and {queries_count} expensive query entries.")
        
        if not force:
            confirm = input("Are you sure you want to clear all collected telemetry data? (y/N): ")
            if confirm.lower().strip() not in ('y', 'yes'):
                print("[INFO] Operation cancelled by user. No data was cleared.")
                conn.close()
                return False

        print("[INFO] Clearing collected data...")
        
        # Delete metrics rows
        if metrics_count > 0:
            cursor.execute("DELETE FROM engine_metrics;")
            print(f"[SUCCESS] Cleared {metrics_count} rows from 'engine_metrics'.")
            
        # Delete queries rows
        if queries_count > 0:
            cursor.execute("DELETE FROM expensive_queries;")
            print(f"[SUCCESS] Cleared {queries_count} rows from 'expensive_queries'.")
            
        conn.commit()
        
        # Reclaim unused space with vacuum
        print("[INFO] Vacuuming database to reclaim space...")
        conn.isolation_level = None
        conn.execute("VACUUM;")
        
        conn.close()
        success_msg = "[SUCCESS] All collected telemetry data has been successfully cleared."
        print(success_msg)
        return True

    except Exception as e:
        print(f"[ERROR] An error occurred while clearing the database: {e}", file=sys.stderr)
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Clear collected telemetry data from the EDPM local SQLite database."
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip confirmation prompt and clear data immediately."
    )
    args = parser.parse_args()
    
    success = clear_collected_data(force=args.yes)
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
