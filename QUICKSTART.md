# EDPM Developer Quickstart & Evaluation Guide

This guide provides the bare minimum steps to quickly stand up the EDPM application for initial developer testing, evaluation, and how to safely tear it all down.

---

## 🚀 1. One-Time Setup

Run this single command from the project root to clone the configuration template (the backend startup script will handle Python virtual environment creation and package installation automatically):

```bash
cp .env.example .env
```

---

## 🟢 2. Start the Application

You will need two terminal windows/tabs open.

### Step A: Start the Backend (Terminal 1)
Run the startup script. This auto-provisions a Python virtual environment, installs dependencies, and boots the backend API:

```bash
./start_backend.sh
```
*The backend is fully up once you see `Uvicorn server running on http://0.0.0.0:8000`.*

### Step B: Start the Frontend (Terminal 2)
In a new terminal window, start the lightweight web server to host the static React dashboard:

```bash
./start_frontend.sh
```
*The frontend is now online at **`http://127.0.0.1:8080`**.*

---

## 🧪 3. Evaluate and Test

1. Open your browser and go to: **`http://127.0.0.1:8080`**
2. **Verify Communication**: You will see three pre-configured database engines (MySQL, Postgres, and MS SQL Server).
3. **Inspect Live Fallbacks**: Since these databases are likely offline on your local host, the backend automatically transitions their status to **`MOCK`** and feeds realistic performance telemetry and expensive query metrics into the UI with zero latency.
4. **Trigger Manual Polling**: Click the **"Sync Engines"** button in the top right to force an instant, synchronized database poll cycle.

---

## 🔴 4. Teardown & Shutdown

To stop all background tasks and shut down both servers safely:

1. **Stop Frontend**: Go to Terminal 2 and press **`Ctrl + C`**.
2. **Stop Backend**: Go to Terminal 1 and press **`Ctrl + C`**.

This cleanly terminates the background database polling scheduler and the static files web server.
