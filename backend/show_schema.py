#!/usr/bin/env python3
"""
EDPM - Engine Database Performance Monitor
CLI script to inspect and beautifully display the schema layout of the local SQLite database cache.
This is used by developers for database inspection, debugging, and troubleshooting.
"""

import os
import sys
import sqlite3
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

def format_banner(text: str) -> str:
    border = "=" * 80
    return f"\n{border}\n  {text.upper()}\n{border}"

def format_section(text: str) -> str:
    border = "-" * 80
    return f"\n  {text}\n  {'-' * len(text)}"

def show_database_schema():
    """Connects to SQLite and prints a beautiful schematic view of tables, columns, and indexes."""
    print(format_banner("EDPM SQLite Cache Schema Inspector"))
    print(f"Database Path: {DB_PATH}")
    
    if not os.path.exists(DB_PATH):
        print("\n[WARN] Cache database file does not exist on disk yet.")
        print("Please start the backend application or run database initialization first.")
        return

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 1. Get List of all user tables
        cursor.execute("""
            SELECT name, sql FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name;
        """)
        tables = cursor.fetchall()

        if not tables:
            print("\n[INFO] No tables found in the database. It might be uninitialized.")
            conn.close()
            return

        print(f"Total Tables Discovered: {len(tables)}")

        # 2. Iterate through each table to print structure
        for t in tables:
            table_name = t['name']
            create_sql = t['sql']
            
            print(format_section(f"Table: {table_name}"))
            
            # Get column details using PRAGMA table_info
            cursor.execute(f"PRAGMA table_info({table_name});")
            columns = cursor.fetchall()
            
            # Print Column Structure Table
            print(f"    {'ID':<4} | {'Column Name':<25} | {'Data Type':<12} | {'NotNull':<8} | {'Dflt Value':<10} | {'PK':<3}")
            print(f"    {'-'*4}-+-{'-'*25}-+-{'-'*12}-+-{'-'*8}-+-{'-'*10}-+-{'-'*3}")
            for col in columns:
                pk_marker = "[X]" if col['pk'] == 1 else ""
                notnull_marker = "Yes" if col['notnull'] == 1 else "No"
                dflt = str(col['dflt_value']) if col['dflt_value'] is not None else "None"
                print(f"    {col['cid']:<4} | {col['name']:<25} | {col['type']:<12} | {notnull_marker:<8} | {dflt:<10} | {pk_marker:<3}")
            
            # Get indexes on this table
            cursor.execute(f"PRAGMA index_list({table_name});")
            indexes = cursor.fetchall()
            
            if indexes:
                print("\n    Indexes Defined:")
                print(f"      {'Index Name':<35} | {'Unique':<8} | {'Columns Included'}")
                print(f"      {'-'*35}-+-{'-'*8}-+-{'-'*25}")
                for idx in indexes:
                    idx_name = idx['name']
                    is_unique = "Yes" if idx['unique'] == 1 else "No"
                    
                    # Get columns for this index
                    cursor.execute(f"PRAGMA index_info({idx_name});")
                    idx_cols = cursor.fetchall()
                    col_names = ", ".join([ic['name'] for ic in idx_cols])
                    
                    print(f"      {idx_name:<35} | {is_unique:<8} | {col_names}")
            else:
                print("\n    Indexes Defined: None")

            # Print Raw SQL DDL Statement
            print("\n    Creation DDL Statement:")
            indented_ddl = "\n".join([f"      {line}" for line in create_sql.strip().split("\n")])
            print(indented_ddl)

        # 3. Overall stats
        print(format_banner("End of Schema Report"))
        conn.close()

    except Exception as e:
        print(f"[ERROR] Failed to read schema from SQLite database: {e}", file=sys.stderr)

if __name__ == "__main__":
    show_database_schema()
