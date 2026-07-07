# EDPM Backend Application Startup & Deployment Guide

This document outlines the detailed startup, configuration, and deployment processes for the Backend Core of the Enterprise Database Performance Monitor (EDPM).

---

## 1. Backend Architecture Overview

The EDPM backend is an ultra-low footprint agentless monitoring agent written in modern **Python (3.8 - 3.11)** using **FastAPI** and native asynchronous patterns (`asyncio`, `aiomysql`, `asyncpg`).

```
                    ┌─────────────────────────┐
                    │     FastAPI Server      │
                    │      (app/main.py)      │
                    └────────────┬────────────┘
                                 │
           ┌─────────────────────┼─────────────────────┐
           ▼                     ▼                     ▼
┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐
│   MySQL Collector  │ │ Postgres Collector │ │  MSSQL Collector   │
│ (app/collectors/*) │ │ (app/collectors/*) │ │ (app/collectors/*) │
└──────────┬─────────┘ └──────────┬─────────┘ └──────────┬─────────┘
           │                     │                     │
           └─────────────────────┼─────────────────────┘
                                 ▼
                     ┌───────────────────────┐
                     │  Local SQLite Cache   │
                     │  (data/metrics/edpm)  │
                     └───────────────────────┘
```

### Key Subsystems:
- **FastAPI REST API**: Serves JSON endpoints for connection configuration, metrics delivery, and manual polling commands.
- **Background Telemetry Loop**: An asynchronous service that wakes up every 15 seconds to poll all configured databases concurrently, store metrics, and purge expired data.
- **Unified Collector Engine**: Uses high-efficiency system tables and Dynamic Management Views (DMVs) to capture CPU, memory, active connection count, cache hit ratios, and expensive queries.
- **High-Fidelity Mock Engine**: Automatically falls back to generating authentic simulated performance waves if a target database profile is offline or unreachable, ensuring zero UI disruption during development.

---

## 2. Configuration & Environment Variables

All settings are managed dynamically via a central Pydantic configuration loader (`backend/app/config.py`) which processes system environment variables and `.env` files.

### Key Configuration Variables (`.env`)

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `PORT` | `8000` | Port on which the FastAPI/Uvicorn server listens. |
| `HOST` | `0.0.0.0` | Network host address to bind the server. |
| `DEBUG_MODE` | `true` | Enables verbose stack traces and logging levels. |
| `STORAGE_DIRECTORY` | `./data/metrics` | Path to store the SQLite metrics database and profiles JSON. |
| `RETENTION_DAYS` | `7` | Number of days of telemetry data to keep before auto-purging. |
| `SECRET_KEY` | `change_this_to_...` | Cryptographic secret for signing session requests safely. |

---

## 3. Startup and Automation Scripts

To simplify setup, dependencies, and starting the system, we have provided the **`start_backend.sh`** utility at the root of the project.

### Walkthrough of `start_backend.sh` Operations:
1. **Directory Correction**: Automatically detects its folder location, making it runnable from anywhere.
2. **Environment Synchronization**: Auto-generates your working `.env` file from the repository `.env.example` template if not present.
3. **Isolated Python Virtual Environment**: 
   - Looks for an existing virtual environment (`venv` or `.venv`).
   - If not found, it automatically provisions a new Python virtual environment in `./venv`.
   - Upgrades `pip` and installs/compiles all required libraries listed in `backend/requirements.txt`.
4. **Dynamic Module Resolution**: Exports `PYTHONPATH` correctly to prevent common `ModuleNotFoundError` issues with nested modules.
5. **Executable Dispatch**: Starts the application using your virtual environment's Python interpreter.

### Running the Script

By default, the script launches the API and the background daemon process:
```bash
# Starts the persistent FastAPI Server
./start_backend.sh
```

To run a quick single-cycle terminal report instead of a persistent server, simply pass custom arguments:
```bash
# Runs a single-cycle CLI report of database profiles
./start_backend.sh cli_run
```

---

## 4. DB Engine Driver Requirements & Connection Rules

EDPM uses native database clients and wrappers to poll database telemetry without requiring any intrusive guest agents.

### Database Client Requirements
*   **MySQL**: Requires database read privileges on `information_schema` and status variables.
*   **PostgreSQL**: Requires read access to system views like `pg_stat_database` and `pg_stat_activity`.
*   **Microsoft SQL Server (CRITICAL RULE)**: 
    To guarantee zero performance degradation or lock contention on active production tables, **all connection sessions targeting MS SQL Server are wrapped in a transaction manager enforcing the non-blocking read isolation state**:
    ```sql
    SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
    ```
    This is executed immediately on session initiation inside `SQLServerMonitor`.

---

## 5. Deployment Options

### Standard Native Linux Service
To run EDPM as a system-controlled background service on Linux Mint or Ubuntu:

1. Create a systemd service file `/etc/systemd/system/edpm-backend.service`:
   ```ini
   [Unit]
   Description=EDPM Backend FastAPI Service
   After=network.target

   [Service]
   User=owner
   WorkingDirectory=/home/owner/Documents/repo/EDPM
   ExecStart=/bin/bash /home/owner/Documents/repo/EDPM/start_backend.sh
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```
2. Enable and start the background agent:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable edpm-backend
   sudo systemctl start edpm-backend
   ```

### Containerized Deployment (Docker)
In production, the backend is built from a slim Debian layer. It exposes port `8000` and maps volume space to persist telemetry databases.

**Build and Run Command:**
```bash
docker-compose up -d --build backend
```

---

## 6. Testing & Verifying Backend Health

We use `pytest` to execute automated test scenarios. These tests run completely inside isolated mock layers to ensure no database state dependencies.

Run the test suite using the activated virtual environment:
```bash
# Activate your venv manually or let start_backend.sh verify packages
source venv/bin/activate

# Execute tests
pytest backend/tests/

# Execute tests in verbose mode
pytest -v backend/tests/
```

---

## 7. Inspecting and Manually Clearing Collected Data

To facilitate testing, verification, and database debugging, three helper Python CLI utilities are available in the backend:

### A. Inspect/Show Collected Data

To beautifully display the currently cached telemetry metrics and expensive queries in your terminal, run the inspector script:

```bash
python3 backend/show_data.py
```

This lists target profile configurations, database file size statistics, and presents clear tabular views of the latest metrics and expensive query lists retrieved from SQLite.

### B. View Database Schema Layout

To view a detailed schematic overview of all tables, columns, constraints, indexes, and raw creation DDL statements within the `edpm.db` cache, run the schema inspector:

```bash
python3 backend/show_schema.py
```

This is extremely helpful for developer troubleshooting and schema verification.

### C. Clear Collected Data

To clear out the mock/simulated database telemetry when transitioning to a live environment, use the dedicated clearing utility:

```bash
# Run the script with interactive confirmation
python3 backend/clear_data.py

# Skip the interactive confirmation prompt (e.g., for automated/testing environments)
python3 backend/clear_data.py --yes
```

This utility connects to the local SQLite Cache database (`data/metrics/edpm.db`), deletes all metric history from `engine_metrics` and `expensive_queries`, and performs a `VACUUM` to minimize the SQLite database file size. Your configured connection profiles remain completely intact, ready to poll real target instances.
