# Enterprise Database Performance Monitor (EDPM)

EDPM is an agentless, high-performance, multi-engine database performance monitoring application. It provides real-time telemetry, storage metrics, and expensive query analysis for **MySQL**, **PostgreSQL**, and **Microsoft SQL Server** instances. With an ultra-low runtime footprint (< 1% overhead), EDPM queries system memory tables and global dynamic management views (DMVs) asynchronously, ensuring your production servers remain fast and unblocked.

---

## Table of Contents
1. [Introduction & Architecture](#1-introduction--architecture)
2. [Prerequisites](#2-prerequisites)
3. [Installation & Setup](#3-installation--setup)
4. [How to Use & Run](#4-how-to-use--run)
5. [Testing & Verification](#5-testing--verification)
6. [Build & Deployment Strategy](#6-build--deployment-strategy)
7. [Developer Guidelines & Safety Rules](#7-developer-guidelines--safety-rules)

---

## 1. Introduction & Architecture

EDPM is split into a completely decoupled backend core and a reactive single-page frontend:

*   **Backend Core (Python 3.8+ / FastAPI)**: 
    *   Orchestrates concurrent async connection polling across registered profiles.
    *   Schedules continuous monitoring loops (15-second background intervals) using Native Async Python patterns.
    *   Stores historical metrics and expensive query snapshots in a lightweight local SQLite database (`data/metrics/edpm.db`).
    *   Exposes clean REST APIs for managing configuration profiles and serving historical datasets to chart components.
*   **Frontend Client (React SPA / Vanilla ES6 / Tailwind CSS)**:
    *   A clean, modern dark-mode Single Page Application loaded entirely in the browser using UMD builds via CDN.
    *   Requires **no compile/build steps** or heavy `node_modules` installation.
    *   Implements live update cycles synchronized with background telemetry intervals.
    *   Visualizes database statistics through customized **Chart.js** renders, tracking storage geometry, active connections, CPU utilization, buffer cache hit ratios, and transaction log truncation states.
*   **Smart Mocking System**:
    *   To streamline local development, if a configured database is offline or unreachable, EDPM automatically falls back to a smart, high-fidelity mock data generator, continuing to feed the UI with authentic performance waveforms.

---

## 2. Prerequisites

### Backend Requirements
*   **Python**: Version `3.8` up to `3.11` is recommended.
*   **Package Manager**: `pip` (included with standard Python installations).
*   **Operating System**: Linux (Linux Mint, Ubuntu, Debian preferred), macOS, or Windows.

### Frontend Requirements
*   **Web Browser**: Any modern browser (Google Chrome, Mozilla Firefox, Microsoft Edge, Safari) supporting modern ES6 and canvas rendering.
*   *Note: Node.js/npm is completely optional and only needed if you wish to serve the frontend using Node-based static file utility servers (e.g., `serve`).*

### Target Database Compatibility (Optional for Live Monitoring)
*   **MySQL**: Version 5.7+ (requires global status query privileges).
*   **PostgreSQL**: Version 12+ (requires access to `pg_stat_database` and `pg_stat_activity`).
*   **Microsoft SQL Server**: 2016+ (requires standard DMV read permissions).

---

## 3. Installation & Setup

Follow these step-by-step instructions to configure and spin up EDPM on your local Linux Mint environment.

### Step 1: Clone the Repository
```bash
git clone https://github.com/your-repo/EDPM.git
cd EDPM
```

### Step 2: Set Up Python Virtual Environment
We recommend utilizing a Python virtual environment to isolate backend dependencies:
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate
```

### Step 3: Install Backend Dependencies
Upgrade `pip` and install the system requirement packages:
```bash
pip install --upgrade pip
pip install -r backend/requirements.txt
```
*Note: The requirements include async drivers (`asyncpg`, `aiomysql`), sync wrappers (`pymssql`, `psycopg2-binary`), and the FastAPI microframework suite (`fastapi`, `uvicorn`, `pydantic-settings`).*

### Step 4: Configure Environment Variables
Copy the environment template file to create your active `.env` configuration:
```bash
cp .env.example .env
```
Open `.env` in your text editor and modify variables as desired:
```ini
# EDPM Server configuration
PORT=8000
HOST=0.0.0.0
DEBUG_MODE=true

# Storage directory for profile settings and metrics databases
STORAGE_DIRECTORY=./data/metrics
RETENTION_DAYS=7

# Secure random string for session safety
SECRET_KEY=change_this_to_a_secure_random_string_in_production
```

### Step 5: Seed Connection Profiles
Upon first launch, the backend will automatically initialize the storage directory and populate a default template profiles file at `./data/metrics/profiles.json`. This provides initial out-of-the-box configurations for MySQL, Postgres, and MS SQL Server.

---

## 4. How to Use & Run

EDPM provides two main operational interfaces: a background service API and an interactive web dashboard.

### 1. Spinning Up the Backend Server
Start the FastAPI server equipped with the automated async database polling loops:
```bash
python backend/app/main.py serve
```
The console will log startup status, initialize the SQLite backend, spin up the background scheduler, and listen at `http://127.0.0.1:8000`.

### 2. Running a Single CLI Poll Cycle
If you prefer running a quick command-line health check instead of a persistent server, run the script without arguments:
```bash
python backend/app/main.py
```
This performs a single concurrent poll of all configured profiles, logs results in a beautifully styled table directly in your terminal, saves data to SQLite, and exits.

### 3. Launching the Frontend Interface
Since the frontend uses direct CDN-loaded dependencies, you can start interacting with it immediately:

*   **Option A: Simple Static Server (Recommended)**
    To avoid browser-specific CORS or file protocol limitations, run a lightweight web server inside the frontend folder:
    ```bash
    # Using python (standard)
    python3 -m http.server -d frontend 8080
    ```
    Then, open `http://127.0.0.1:8080` in your web browser.

*   **Option B: Node.js static serving**
    If Node.js is installed on your machine, serve with:
    ```bash
    npx serve frontend
    ```

*   **Option C: Direct Browser Execution**
    Simply open the `frontend/index.html` file directly in your browser.

---

## 5. Testing & Verification

All automated tests use `pytest` and execute within isolated mock boundaries to verify metrics generation and engine collection logic.

### Run All Unit and Integration Tests
Execute the test runner within your active virtual environment:
```bash
pytest backend/tests/
```

To see descriptive verbose test outputs, run:
```bash
pytest -v backend/tests/
```

### Testing Strategy
*   **Driver Mock Telemetry Isolation (`test_collectors.py`)**: Intercepts internal connection streams and substitutes static data metrics, verifying that drivers parse responses correctly and convert database metrics without unhandled exceptions.
*   **Flat-file Data Retention Purging**: Validates that SQLite metric cleaning routines successfully purge all telemetry records older than the `RETENTION_DAYS` setting while leaving current records intact.

---

## 6. Build & Deployment Strategy

For production environments, we recommend deploying EDPM within a containerized Docker architecture. This separates the persistent telemetry collector from static dashboard delivery.

### Container Architecture Overview
*   **Backend Service**: Runs `uvicorn` bounded to a WSGI/ASGI high-performance server (such as Gunicorn) utilizing a production-ready container.
*   **Frontend Service**: Served via an optimized `NGINX` container that acts both as a static file deliverer and a reverse-proxy directing API traffic to the backend.

### Standard Docker Setup

#### 1. Backend Dockerfile (`backend/Dockerfile`)
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies required for database client drivers (like MSSQL/Postgres)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["python", "app/main.py", "serve"]
```

#### 2. Nginx configuration (`nginx.conf`)
```nginx
server {
    listen 80;
    server_name localhost;

    location / {
        root /usr/share/nginx/html;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    location /api {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

#### 3. Compose Deployment (`docker-compose.yml`)
```yaml
version: '3.8'

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    volumes:
      - ./data:/app/data
    environment:
      - PORT=8000
      - HOST=0.0.0.0
      - DEBUG_MODE=false
      - STORAGE_DIRECTORY=/app/data/metrics
      - RETENTION_DAYS=14
    restart: always

  frontend:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./frontend:/usr/share/nginx/html
      - ./nginx.conf:/etc/nginx/conf.d/default.conf
    depends_on:
      - backend
    restart: always
```

---

## 7. Developer Guidelines & Safety Rules

Developers extending EDPM must adhere strictly to the following performance and security guidelines:

### 1. Microsoft SQL Server Isolation Safety (CRITICAL)
To avoid locking active client tables and causing resource contention on production databases, **all connection sessions touching MS SQL Server must apply the non-blocking transaction level**.
Wrap every MSSQL execution routine in a context manager or connection flow that enforces:
```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
```
This must be executed **immediately** upon opening any connection.

### 2. Agentless and Low Overhead Design
*   Ensure all new query scripts access global dynamic management views (DMVs) or cached system statistics instead of running heavy tablespaces scans.
*   Limit data collection polling frequencies appropriately. Follow the **Three-Tier Collection Grid**:
    *   **Tier 1 (Fast Loop: 10s–30s)**: Simple connection status, session totals, and raw CPU/memory indicators.
    *   **Tier 2 (Telemetry Loop: 60s–300s)**: Cache utilization ratios and system wait states.
    *   **Tier 3 (Inventory Loop: 1h–24h)**: Large geometry file profiles, database backups checkpoints, and physical partition sizes.

### 3. Git Rules & Code Cleanliness
*   Never write placeholders or temporary `# TODO` notes in production paths.
*   Before running any filesystem-altering script, test suite write sequence, or multi-file refactor, ensure you are on a dedicated development git branch.
