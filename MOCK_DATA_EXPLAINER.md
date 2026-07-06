# Why Does the Dashboard Show "Live" Data? (Explainer)

This document explains why the Engine Database Performance Monitor (EDPM) dashboard displays fluctuating, highly realistic performance metrics for all database engines (MySQL, PostgreSQL, and SQL Server), even when no actual database servers are running on your machine (or if the application has no access/credentials to them).

---

## The Short Answer

The EDPM application is designed to be **fault-tolerant and resilient**. If any of the configured database engines are offline, unreachable, or misconfigured, the backend automatically falls back to **custom database-specific mock-data generators**. 

These generators run inside a background polling thread, generate fluctuating metrics and realistic query profiles, and write them directly into a local SQLite database (`data/metrics/edpm.db`). The frontend web application queries this local SQLite database, resulting in a fully populated and dynamic dashboard regardless of actual database connectivity.

---

## Detailed Architectural Breakdown

### 1. Pre-Configured Database Profiles
When the application starts, it reads database target profiles from a flat JSON file: `data/metrics/profiles.json`. By default, this file contains three production-like profiles:
*   **srv_mysql_prod_01**: Production MySQL Cluster (expected on `127.0.0.1:3306`)
*   **srv_postgres_prod_01**: Production Postgres Primary (expected on `127.0.0.1:5432`)
*   **srv_mssql_prod_01**: Production Core MS SQL (expected on `127.0.0.1:1433`)

### 2. The Background Polling Cycle
In `backend/app/main.py`, a background continuous polling loop (`periodic_polling_loop`) is initiated upon startup.
*   It runs automatically every **15 seconds**.
*   It loads the active profiles from `profiles.json`.
*   It concurrent-polls each target database using the `poll_all_engines` routine.

### 3. Connection Health Check (Ping)
For each profile, the backend instantiates a database-specific monitor (`MySQLMonitor`, `PostgresMonitor`, or `SQLServerMonitor`).
*   The monitor first executes a rapid `ping()` method to check if the target database is reachable.
*   If the ping fails, the status is set to `"mock"` (or `"error"`).

### 4. Resilient Fallback to Mock Data
During metric collection (`collect_metrics`) and expensive query collection (`collect_expensive_queries`), the code is wrapped in try-except blocks:

```python
# From backend/app/collectors/mysql.py
async def collect_metrics(self) -> Dict[str, Any]:
    def _sync_collect():
        conn = None
        try:
            conn = self._get_connection()
            # ... try to collect real metrics from PERFORMANCE_SCHEMA ...
            return metrics
        except Exception:
            # Resilient fallback
            return self.generate_mock_metrics()
        finally:
            if conn:
                conn.close()
    return await asyncio.to_thread(_sync_collect)
```

### 5. High-Fidelity Engine-Specific Simulators
To make the fallback data useful for testing, demonstrations, and dashboard validation, each monitor class generates unique, fluctuating, and realistic metrics:

*   **MySQL Simulator (`MySQLMonitor`)**: Fluctuates CPU utilization between 8% - 25%, Memory between 55% - 72%, active connections between 15 - 60, and Page Life Expectancy between 3,200 and 5,800. It also generates sample MySQL slow queries like:
    *   `SELECT * FROM users WHERE status = 'active' AND last_login > ?`
    *   `SELECT COUNT(*), category_id FROM products GROUP BY category_id ORDER BY 1 DESC`
*   **PostgreSQL Simulator (`PostgresMonitor`)**: Simulates PG-specific patterns and query signatures, fluctuating cache hit ratios between 98.5% and 99.9%.
*   **SQL Server Simulator (`SQLServerMonitor`)**: Simulates MS SQL Server metrics (such as Page Life Expectancy and Buffer Cache Hit Ratio variables) and produces expensive T-SQL query plans.

### 6. Local SQLite Storage & Frontend Delivery
Once metrics are captured (whether real or mock), they are persisted to a central local database:
*   The backend saves the timestamped data to the **SQLite database at `data/metrics/edpm.db`**.
*   The frontend dashboard (rendering `frontend/index.html`) regularly polls the FastAPI endpoint `/api/metrics/latest` and `/api/metrics/historical`.
*   Because the local SQLite database always contains a continuous series of metrics (generated every 15 seconds by the background service), the frontend renders beautifully fluctuating charts and live transaction histories as if it were actively streaming real-world telemetry.

---

## How to Connect Your Real MySQL Database

If you have a local MySQL server and want to view its *real* performance metrics instead of mock metrics, you can configure EDPM to connect to it:

1.  **Configure credentials**: Update the MySQL profile in `data/metrics/profiles.json` (or via the UI profile manager, if active) with your database's actual:
    *   `host` (e.g., `127.0.0.1` or your docker service name)
    *   `port` (e.g., `3306`)
    *   `username`
    *   `password`
2.  **Enable Performance Schema**: Ensure that your MySQL server has `performance_schema` enabled (it is enabled by default in MySQL 5.6+). This allows the collector to query actual status tables and SQL statement summaries.
3.  **Restart the backend**: Restart EDPM backend (`./start_backend.sh`). The backend's `ping()` health check will now succeed, switching the dashboard's status indicator from `MOCK` to `LIVE` and querying actual performance variables from your local MySQL instance.
