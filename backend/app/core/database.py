import sqlite3
import os
import asyncio
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from backend.app.config import settings

DB_PATH = os.path.join(settings.STORAGE_DIRECTORY, "edpm.db")

def init_db():
    """Initializes the SQLite database and creates the tables if they don't exist."""
    settings.ensure_storage_dirs()
    settings.ensure_storage_dirs()
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Table for database engine telemetry metrics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS engine_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT "unknown",
                cpu_utilization REAL,
                memory_pct REAL,
                active_connections INTEGER,
                buffer_cache_hit_ratio REAL,
                page_life_expectancy INTEGER
            );
        """)
        
        # Table for database engine expensive queries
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
        
        # Create indexes for fast querying
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_profile_timestamp ON engine_metrics(profile_id, timestamp);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_profile_timestamp ON expensive_queries(profile_id, timestamp);")
        
        conn.commit()
    except sqlite3.Error as e:
        raise Exception(f"SQLite database initialization failed: {e}") from e
    finally:
        if conn:
            conn.close()

def save_metrics_sync(profile_id: str, timestamp: str, metrics: Dict[str, Any]):
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO engine_metrics (
                profile_id, timestamp, status, cpu_utilization, memory_pct, 
                active_connections, buffer_cache_hit_ratio, page_life_expectancy
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            profile_id,
            timestamp,
            metrics.get("status", "unknown"),
            metrics.get("cpu_utilization"),
            metrics.get("memory_pct"),
            metrics.get("active_connections"),
            metrics.get("buffer_cache_hit_ratio"),
            metrics.get("page_life_expectancy")
        ))
        conn.commit()
    except sqlite3.Error as e:
        raise Exception(f"Failed to save metrics for profile {profile_id}: {e}") from e
    finally:
        if conn:
            conn.close()

def save_expensive_queries_sync(profile_id: str, timestamp: str, queries: List[Dict[str, Any]]):
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        for q in queries:
            cursor.execute("""
                INSERT INTO expensive_queries (
                    profile_id, timestamp, query_text, execution_count, cpu_time_ms, logical_reads
                ) VALUES (?, ?, ?, ?, ?, ?);
            """, (
                profile_id,
                timestamp,
                q.get("query_text", ""),
                q.get("execution_count", 0),
                q.get("cpu_time_ms", 0.0),
                q.get("logical_reads", 0)
            ))
        conn.commit()
    except sqlite3.Error as e:
        raise Exception(f"Failed to save expensive queries for profile {profile_id}: {e}") from e
    finally:
        if conn:
            conn.close()

def get_latest_metrics_sync() -> Dict[str, Dict[str, Any]]:
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        # Query to get the latest metric row for each profile_id
        cursor.execute("""
            SELECT m1.* 
            FROM engine_metrics m1
            INNER JOIN (
                SELECT profile_id, MAX(timestamp) as max_ts
                FROM engine_metrics
                GROUP BY profile_id
            ) m2 ON m1.profile_id = m2.profile_id AND m1.timestamp = m2.max_ts
        ;""")
        rows = cursor.fetchall()
        result = {}
        for r in rows:
            data = dict(r)
            # Ensure a status is always present, defaulting to "unknown" if not found
            if "status" not in data or data["status"] is None:
                data["status"] = "unknown"
            
            # Determine status based on metric freshness
            last_metric_timestamp = datetime.fromisoformat(data["timestamp"])
            now = datetime.now(timezone.utc).replace(tzinfo=None) # Assume collected timestamps are naive UTC for comparison

            if (now - last_metric_timestamp) < timedelta(seconds=settings.METRIC_FRESHNESS_THRESHOLD_SECONDS):
                data["status"] = "live"
            else:
                data["status"] = "offline"

            result[r["profile_id"]] = data
        return result
    except sqlite3.Error as e:
        raise Exception(f"Failed to retrieve latest metrics: {e}") from e
    finally:
        if conn:
            conn.close()

def get_historical_metrics_sync(profile_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM engine_metrics 
            WHERE profile_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?;
        """, (profile_id, limit))
        rows = cursor.fetchall()
        # Reverse to have chronologically ascending order for charts
        return [dict(r) for r in reversed(rows)]
    except sqlite3.Error as e:
        raise Exception(f"Failed to retrieve historical metrics for profile {profile_id}: {e}") from e
    finally:
        if conn:
            conn.close()

def get_latest_expensive_queries_sync(profile_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        # Get latest batch timestamp for this profile_id
        cursor.execute("""
            SELECT MAX(timestamp) FROM expensive_queries WHERE profile_id = ?;
        """, (profile_id,))
        row = cursor.fetchone()
        if not row or row[0] is None:
            return []
        
        latest_ts = row[0]
        cursor.execute("""
            SELECT * FROM expensive_queries 
            WHERE profile_id = ? AND timestamp = ?
            ORDER BY cpu_time_ms DESC
            LIMIT ?;
        """, (profile_id, latest_ts, limit))
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    except sqlite3.Error as e:
        raise Exception(f"Failed to retrieve expensive queries for profile {profile_id}: {e}") from e
    finally:
        if conn:
            conn.close()

def purge_old_data_sync(retention_days: int):
    conn = None # Initialize conn to None
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM engine_metrics 
            WHERE datetime(timestamp) < datetime(\'now\', \'-\' || ? || \' days\');
        """, (retention_days,))
        cursor.execute("""
            DELETE FROM expensive_queries 
            WHERE datetime(timestamp) < datetime(\'now\', \'-\' || ? || \' days\');
        """, (retention_days,))
        conn.commit()
    except sqlite3.Error as e:
        raise Exception(f"Failed to purge old data: {e}") from e
    finally:
        if conn:
            conn.close()

def save_metrics_sync(profile_id: str, timestamp: str, metrics: Dict[str, Any]):
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO engine_metrics (
                profile_id, timestamp, status, cpu_utilization, memory_pct, 
                active_connections, buffer_cache_hit_ratio, page_life_expectancy
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            profile_id,
            timestamp,
            metrics.get("status", "unknown"),
            metrics.get("cpu_utilization"),
            metrics.get("memory_pct"),
            metrics.get("active_connections"),
            metrics.get("buffer_cache_hit_ratio"),
            metrics.get("page_life_expectancy")
        ))
        conn.commit()
    finally:
        conn.close()

def save_expensive_queries_sync(profile_id: str, timestamp: str, queries: List[Dict[str, Any]]):
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        for q in queries:
            cursor.execute("""
                INSERT INTO expensive_queries (
                    profile_id, timestamp, query_text, execution_count, cpu_time_ms, logical_reads
                ) VALUES (?, ?, ?, ?, ?, ?);
            """, (
                profile_id,
                timestamp,
                q.get("query_text", ""),
                q.get("execution_count", 0),
                q.get("cpu_time_ms", 0.0),
                q.get("logical_reads", 0)
            ))
        conn.commit()
    finally:
        conn.close()

def get_latest_metrics_sync() -> Dict[str, Dict[str, Any]]:
    """Returns the most recent metrics for each profile_id."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        # Query to get the latest metric row for each profile_id
        cursor.execute("""
            SELECT m1.* 
            FROM engine_metrics m1
            INNER JOIN (
                SELECT profile_id, MAX(timestamp) as max_ts
                FROM engine_metrics
                GROUP BY profile_id
            ) m2 ON m1.profile_id = m2.profile_id AND m1.timestamp = m2.max_ts
        ;""")
        rows = cursor.fetchall()
        result = {}
        for r in rows:
            data = dict(r)
            # Ensure a status is always present, defaulting to "unknown" if not found
            if "status" not in data or data["status"] is None:
                data["status"] = "unknown"
            
            # Determine status based on metric freshness
            last_metric_timestamp = datetime.fromisoformat(data["timestamp"])
            now = datetime.now(timezone.utc).replace(tzinfo=None) # Assume collected timestamps are naive UTC for comparison

            if (now - last_metric_timestamp) < timedelta(seconds=settings.METRIC_FRESHNESS_THRESHOLD_SECONDS):
                data["status"] = "live"
            else:
                data["status"] = "offline"

            result[r["profile_id"]] = data
        return result
    finally:
        conn.close()

def get_historical_metrics_sync(profile_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Returns the historical metrics for a specific profile_id, ordered by time ascending."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM engine_metrics 
            WHERE profile_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?;
        """, (profile_id, limit))
        rows = cursor.fetchall()
        # Reverse to have chronologically ascending order for charts
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()

def get_latest_expensive_queries_sync(profile_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Returns the most recent expensive queries for a specific profile_id."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        # Get latest batch timestamp for this profile_id
        cursor.execute("""
            SELECT MAX(timestamp) FROM expensive_queries WHERE profile_id = ?;
        """, (profile_id,))
        row = cursor.fetchone()
        if not row or row[0] is None:
            return []
        
        latest_ts = row[0]
        cursor.execute("""
            SELECT * FROM expensive_queries 
            WHERE profile_id = ? AND timestamp = ?
            ORDER BY cpu_time_ms DESC
            LIMIT ?;
        """, (profile_id, latest_ts, limit))
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def purge_old_data_sync(retention_days: int):
    """Purges metrics and expensive queries older than retention_days."""
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM engine_metrics 
            WHERE datetime(timestamp) < datetime('now', '-' || ? || ' days');
        """, (retention_days,))
        cursor.execute("""
            DELETE FROM expensive_queries 
            WHERE datetime(timestamp) < datetime('now', '-' || ? || ' days');
        """, (retention_days,))
        conn.commit()
    finally:
        conn.close()

# Async Wrappers
async def async_init_db():
    await asyncio.to_thread(init_db)

async def async_save_metrics(profile_id: str, timestamp: str, metrics: Dict[str, Any]):
    await asyncio.to_thread(save_metrics_sync, profile_id, timestamp, metrics)

async def async_save_expensive_queries(profile_id: str, timestamp: str, queries: List[Dict[str, Any]]):
    await asyncio.to_thread(save_expensive_queries_sync, profile_id, timestamp, queries)

async def async_get_latest_metrics() -> Dict[str, Dict[str, Any]]:
    return await asyncio.to_thread(get_latest_metrics_sync)

async def async_get_historical_metrics(profile_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(get_historical_metrics_sync, profile_id, limit)

async def async_get_latest_expensive_queries(profile_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(get_latest_expensive_queries_sync, profile_id, limit)

async def async_purge_old_data(retention_days: int):
    await asyncio.to_thread(purge_old_data_sync, retention_days)
