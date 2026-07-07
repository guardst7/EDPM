#!/usr/bin/env python3
"""
EDPM - Engine Database Performance Monitor
CLI script to retrieve and beautifully display the collected database telemetry metrics 
and expensive queries from the local SQLite database cache.
"""

import os
import sys
import sqlite3
from pathlib import Path
from datetime import datetime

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
from backend.app.config import settings

def format_header(title: str) -> str:
    border = "=" * 80
    return f"\n{border}\n  {title.upper()}\n{border}"

def format_sub_header(title: str) -> str:
    border = "-" * 80
    return f"\n  {title}\n  {'-' * len(title)}"

def show_collected_data():
    """Reads and beautifully prints the current contents of the local SQLite cache."""
    print(format_header("EDPM Database Cache Inspector"))
    print(f"Database Location: {DB_PATH}")
    
    if not os.path.exists(DB_PATH):
        print("\n[INFO] Cache database file does not exist on disk yet.")
        print("Run the application background worker or UI first to generate telemetry.")
        return

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 1. Database File Statistics
        size_kb = os.path.getsize(DB_PATH) / 1024.0
        
        # Check metrics table count
        try:
            cursor.execute("SELECT COUNT(*) FROM engine_metrics;")
            metrics_count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            metrics_count = "Table does not exist"
            
        # Check queries table count
        try:
            cursor.execute("SELECT COUNT(*) FROM expensive_queries;")
            queries_count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            queries_count = "Table does not exist"

        print(f"File Size:         {size_kb:.2f} KB")
        print(f"Total Metric Rows: {metrics_count}")
        print(f"Total Query Rows:  {queries_count}")

        # 2. Configured Database Profiles
        print(format_header("Configured Target Profiles"))
        try:
            profiles = settings.load_profiles()
            if not profiles:
                print("  No target profiles found.")
            else:
                # Table format
                print(f"  {'Profile ID':<25} | {'Profile Name':<30} | {'Engine':<10} | {'Host/Port':<20}")
                print(f"  {'-'*25}-+-{'-'*30}-+-{'-'*10}-+-{'-'*20}")
                for pid, prof in profiles.items():
                    host_port = f"{prof.host}:{prof.port}"
                    print(f"  {prof.id:<25} | {prof.name:<30} | {prof.engine:<10} | {host_port:<20}")
        except Exception as e:
            print(f"  Error loading profiles config: {e}")

        # 3. Latest Telemetry Metrics
        print(format_header("Latest Telemetry Metrics (Per Profile)"))
        if isinstance(metrics_count, int) and metrics_count > 0:
            cursor.execute("""
                SELECT m1.* 
                FROM engine_metrics m1
                INNER JOIN (
                    SELECT profile_id, MAX(timestamp) as max_ts
                    FROM engine_metrics
                    GROUP BY profile_id
                ) m2 ON m1.profile_id = m2.profile_id AND m1.timestamp = m2.max_ts;
            """)
            latest_rows = cursor.fetchall()
            
            if not latest_rows:
                print("  No recent metric data found.")
            else:
                for r in latest_rows:
                    print(format_sub_header(f"Profile: {r['profile_id']} (at {r['timestamp']})"))
                    print(f"    CPU Utilization:          {r['cpu_utilization'] if r['cpu_utilization'] is not None else 'N/A':>6}%")
                    print(f"    Memory Utilization:       {r['memory_pct'] if r['memory_pct'] is not None else 'N/A':>6}%")
                    print(f"    Active Connection Count:  {r['active_connections'] if r['active_connections'] is not None else 'N/A':>6}")
                    print(f"    Buffer Cache Hit Ratio:   {r['buffer_cache_hit_ratio'] if r['buffer_cache_hit_ratio'] is not None else 'N/A':>6}%")
                    print(f"    Page Life Expectancy:     {r['page_life_expectancy'] if r['page_life_expectancy'] is not None else 'N/A':>6} seconds")
        else:
            print("  No metric records to display.")

        # 4. Latest Expensive Queries
        print(format_header("Latest Expensive Queries (Per Profile)"))
        if isinstance(queries_count, int) and queries_count > 0:
            # Get latest query batch timestamp for each profile
            cursor.execute("""
                SELECT DISTINCT profile_id FROM expensive_queries;
            """)
            profile_ids = [row[0] for row in cursor.fetchall()]
            
            if not profile_ids:
                print("  No query records found.")
            else:
                for p_id in profile_ids:
                    # Get latest batch for this profile
                    cursor.execute("""
                        SELECT MAX(timestamp) FROM expensive_queries WHERE profile_id = ?;
                    """, (p_id,))
                    latest_ts = cursor.fetchone()[0]
                    
                    cursor.execute("""
                        SELECT * FROM expensive_queries 
                        WHERE profile_id = ? AND timestamp = ?
                        ORDER BY cpu_time_ms DESC
                        LIMIT 5;
                    """, (p_id, latest_ts))
                    queries = cursor.fetchall()
                    
                    print(format_sub_header(f"Profile: {p_id} (Latest Batch: {latest_ts})"))
                    
                    # Table headers
                    print(f"    {'Exec Count':<10} | {'CPU Time (ms)':<14} | {'Logical Reads':<14} | {'SQL Query Text'}")
                    print(f"    {'-'*10}-+-{'-'*14}-+-{'-'*14}-+-{'-'*34}")
                    for q in queries:
                        truncated_text = q['query_text'].strip().replace("\n", " ")
                        if len(truncated_text) > 80:
                            truncated_text = truncated_text[:77] + "..."
                        print(f"    {q['execution_count']:<10} | {q['cpu_time_ms']:<14.2f} | {q['logical_reads']:<14} | {truncated_text}")
        else:
            print("  No expensive query records to display.")

        conn.close()
        print("\n" + "=" * 80 + "\n")

    except Exception as e:
        print(f"[ERROR] Failed to read database: {e}", file=sys.stderr)

if __name__ == "__main__":
    show_collected_data()
