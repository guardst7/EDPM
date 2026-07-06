# EDPM Application Startup & Deployment Guide

This document outlines the startup scripts, deployment procedures, and configurations to run both the backend and frontend of the Enterprise Database Performance Monitor (EDPM).

---

## Architecture Overview

EDPM consists of two decoupled components:
1. **Backend Core (FastAPI)**: Serves a REST API on port `8000` (default) and runs continuous, asynchronous collection loops of target database metrics.
2. **Frontend Client (React/HTML5)**: A single-page, responsive, dark-mode dashboard. Since it loads dependencies directly via CDN and handles all client-side UI rendering, it can be served with any simple static web server.

---

## Startup Scripts

To simplify operations, we have provided two main executable shell scripts at the root level of the project.

### 1. Backend Startup Script (`start_backend.sh`)

This script handles full backend setup, dependency management, and service initialization.

**Key Features:**
- Automatically identifies or sets up a dedicated Python virtual environment (`venv`).
- Auto-copies `.env.example` to `.env` if no environment configuration exists.
- Installs and upgrades all required backend dependencies listed in `backend/requirements.txt`.
- Configures the `PYTHONPATH` dynamically so internal application modules resolve without issue.
- Runs the FastAPI web server by default, but allows forwarding custom arguments (e.g., `./start_backend.sh cli_run` to execute a single telemetry polling cycle and print a styled ASCII table).

**Usage:**
```bash
# Start backend server (listening on http://127.0.0.1:8000)
./start_backend.sh

# Run a single database health check CLI cycle
./start_backend.sh cli_run
```

---

### 2. Frontend Startup Script (`start_frontend.sh`)

This script serves the frontend application using Python's native lightweight HTTP static server.

**Key Features:**
- Runs instantly on any system where Python 3 is installed.
- No heavy compile or build steps required. No `node_modules` or npm installs needed.
- Solves browser-specific CORS and file protocol limitations by mounting a proper HTTP interface.
- Allows starting on custom ports (defaults to port `8080`).

**Usage:**
```bash
# Start frontend web server (listening on http://127.0.0.1:8080)
./start_frontend.sh

# Start frontend web server on a custom port
./start_frontend.sh 9090
```

---

## Full Local Deployment Walkthrough

To run EDPM locally from scratch:

1. **Clone and Navigate to Repository**
   ```bash
   git clone <repository_url>
   cd EDPM
   ```

2. **Start the Backend**
   In your first terminal tab/window:
   ```bash
   ./start_backend.sh
   ```
   *Expected Output:*
   ```text
   [INFO] Starting EDPM Backend setup and launch sequence...
   [INFO] No Python virtual environment detected. Creating one now...
   [SUCCESS] Created virtual environment in ./venv
   [INFO] Upgrading pip and installing requirements...
   [SUCCESS] All dependencies installed successfully.
   [INFO] Launching EDPM Backend with arguments: serve
   ...
   INFO:     Started server process [12345]
   INFO:     Uvicorn server running on http://0.0.0.0:8000 (Press CTRL+C to quit)
   ```

3. **Start the Frontend**
   In your second terminal tab/window:
   ```bash
   ./start_frontend.sh
   ```
   *Expected Output:*
   ```text
   [INFO] Starting EDPM Frontend web server setup...
   [INFO] Launching native Python HTTP static web server...
   [INFO] Serving files from: ./frontend
   [SUCCESS] Frontend is now available at: http://127.0.0.1:8080
   Press Ctrl+C to stop the frontend server.
   ```

4. **Access the Dashboard**
   Open your browser and navigate to **`http://127.0.0.1:8080`**.
   The dashboard will automatically sync with the backend APIs at `http://127.0.0.1:8000`.

---

## Production / Docker Container Deployment

For production grade deployments, EDPM includes full support for Docker Compose. This packages both layers into highly efficient, isolated containers:

### 1. Build and Run the Stack
To build images and start the services together in detached mode:
```bash
docker-compose up -d --build
```

### 2. Nginx Reverse Proxy
The Docker setup configures `NGINX` to serve static frontend files on port `80` and route any API requests prefixed with `/api` directly to the FastAPI container. This completely eliminates CORS overhead.
