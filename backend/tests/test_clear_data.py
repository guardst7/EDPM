import os
import pytest
import sqlite3
from unittest.mock import patch
from backend.clear_data import clear_collected_data

@pytest.fixture
def temp_db(tmp_path):
    """Fixture to create a temporary test SQLite database with schema and mock data."""
    db_file = tmp_path / "test_edpm.db"
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    
    # Create the tables matching app/core/database.py schema
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS engine_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            cpu_utilization REAL,
            memory_pct REAL,
            active_connections INTEGER,
            buffer_cache_hit_ratio REAL,
            page_life_expectancy INTEGER
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expensive_queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            query_text TEXT NOT NULL,
            execution_count INTEGER,
            cpu_time_ms REAL,
            logical_reads INTEGER
        );
    """)
    
    # Insert some mock metrics data
    cursor.execute("""
        INSERT INTO engine_metrics (profile_id, timestamp, cpu_utilization, memory_pct)
        VALUES ('srv_test_01', '2026-07-06T12:00:00Z', 12.5, 45.0);
    """)
    
    # Insert some mock expensive queries data
    cursor.execute("""
        INSERT INTO expensive_queries (profile_id, timestamp, query_text, execution_count)
        VALUES ('srv_test_01', '2026-07-06T12:00:00Z', 'SELECT * FROM users;', 5);
    """)
    
    conn.commit()
    conn.close()
    
    return str(db_file)

def test_clear_collected_data(temp_db):
    """Test that clear_collected_data deletes all rows from the database."""
    # Patch the DB_PATH to point to our temporary database
    with patch("backend.clear_data.DB_PATH", temp_db):
        # Verify rows exist before clearing
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM engine_metrics;")
        assert cursor.fetchone()[0] == 1
        cursor.execute("SELECT COUNT(*) FROM expensive_queries;")
        assert cursor.fetchone()[0] == 1
        conn.close()
        
        # Run clear script with force=True to skip interactive prompt
        success = clear_collected_data(force=True)
        assert success is True
        
        # Verify rows are deleted after clearing
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM engine_metrics;")
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT COUNT(*) FROM expensive_queries;")
        assert cursor.fetchone()[0] == 0
        conn.close()

def test_clear_collected_data_no_file():
    """Test that clear_collected_data handles a non-existent database file gracefully."""
    non_existent_path = "/path/to/some/non_existent_db.db"
    with patch("backend.clear_data.DB_PATH", non_existent_path):
        success = clear_collected_data(force=True)
        assert success is True
