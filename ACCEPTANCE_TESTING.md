# EDPM User Acceptance Testing (UAT) Guide

This document describes the validation scenarios and step-by-step procedures to perform User Acceptance Testing (UAT) on the Enterprise Database Performance Monitor (EDPM). Use this guide to verify that all modules are fully integrated and operating correctly.

---

## 🛠 Prerequisites for Testing
1. Both Backend and Frontend applications are running (see `QUICKSTART.md`).
2. Browser window is active at **`http://127.0.0.1:8080`**.

---

## 📋 Test Scenario Matrix

| Test ID | Component Under Test | Objective | Success Criteria |
| :--- | :--- | :--- | :--- |
| **UAT-01** | **Multi-Engine Side Panel** | Verify loading and selection of database configuration profiles. | All three profiles load successfully, showing host/port; clicking active buttons switches active database focus. |
| **UAT-02** | **Telemetry Summary Cards**| Validate real-time KPI card rendering (CPU, connections, cache-hit-ratio). | Cards load, progress bars fill proportionally, and fallback tags indicate live/mock state. |
| **UAT-03** | **Manual Sync Trigger** | Test instant database synchronization and collection bypass. | Clicking "Sync Engines" flashes loading indicator, makes a successful API post, and updates charts/tables instantly. |
| **UAT-04** | **Time-Series Charts** | Verify Chart.js integration, drawing precision, and cyclical updates. | Dynamic lines trace active trends; time axis prints clean timestamps matching host clock. |
| **UAT-05** | **Expensive Query DMV Tab** | Validate DMV table parsing, styling, metrics, and search filtering. | Query statements render in specialized code blocks; filter inputs limit query listings instantly in real-time. |
| **UAT-06** | **Auto-Purge & Retention** | Verify background SQLite data curation routines. | SQLite DB grows during runs, and old records are successfully deleted according to configuration bounds. |

---

## 📝 Step-by-Step Test Scenarios

### UAT-01: Engine Profile Navigation
- **Step 1**: Load `http://127.0.0.1:8080` in your web browser.
- **Step 2**: Observe the left side-panel titled **"Database Engines"**.
- **Step 3**: Verify that three default profiles appear:
  - `Production MySQL Cluster`
  - `Production Postgres Primary`
  - `Production Core MS SQL`
- **Step 4**: Click on `Production Postgres Primary`.
- **Expected Outcome**: The header and active database focus switch instantly. The host indicator changes to `127.0.0.1:5432`.

---

### UAT-02: Telemetry Summary Cards & Mock Fallbacks
- **Step 1**: Select any profile from the sidebar (e.g. `Production Core MS SQL`).
- **Step 2**: Look at the three summary cards at the top of the dashboard.
- **Step 3**: Verify the following details:
  - **Host CPU Utilization Card**: Shows a percentage, includes a blue fill progress bar, and updates dynamically.
  - **Active Connections Card**: Displays active threads and shows the sub-label `"Telemetry Live Fallback Active"` if the engine is running in simulated mode.
  - **Buffer Cache Hit Ratio Card**: Shows a precise percentage value (e.g., `99.41%`) and outputs the `"Page Life Expectancy"` in seconds.
- **Expected Outcome**: All cards are fully populated with metrics; there are no blank, undefined, or broken fields.

---

### UAT-03: Manual Engine Sync Trigger
- **Step 1**: Locate the **"Sync Engines"** button in the top right-hand corner of the page.
- **Step 2**: Click the button.
- **Step 3**: Observe the button status. It should change to `"Syncing..."` and display a spinning refresh icon.
- **Step 4**: After 1-2 seconds, observe that the button reverts to `"Sync Engines"`.
- **Expected Outcome**: The browser successfully triggers a POST request to `/api/trigger-poll` on the backend, forcing a manual sweep of all engines. The charts and query lists update immediately with new data points.

---

### UAT-04: Chart.js Line Trends
- **Step 1**: Scroll to the middle of the screen to view **"CPU Trend"** and **"Active Connections Trend"** charts.
- **Step 2**: Verify that line charts are rendered on a dark background.
- **Step 3**: Hover your cursor over points on the trends to verify that interactive tooltips display exact metric values.
- **Step 4**: Wait for the default polling interval (5 seconds) and verify that a new data point is automatically appended to the right of the lines.
- **Expected Outcome**: The lines render cleanly, scale dynamically, and update synchronously with background loops.

---

### UAT-05: Resource Intensive Query DMV Filtering
- **Step 1**: Scroll to the bottom of the dashboard to view the **"Resource Intensive Queries"** table.
- **Step 2**: Verify that queries are beautifully isolated in monospaced code blocks.
- **Step 3**: Look at the metric columns: `Executions`, `CPU Time`, and `Logical Reads` (which are formatted with commas).
- **Step 4**: Type a specific SQL command or keyword into the search bar (e.g. type `"SELECT"` or `"UPDATE"`).
- **Expected Outcome**: The table filters down instantly to show only query texts containing the matching keyword. Clearing the search input restores the complete table view.

---

### UAT-06: Local SQLite Database Diagnostics
- **Step 1**: Open a terminal at the project root folder.
- **Step 2**: Ensure the backend is running and writing metrics.
- **Step 3**: Verify that the database file has been successfully created:
  ```bash
  ls -lh data/metrics/edpm.db
  ```
- **Step 4 (Optional)**: If you have `sqlite3` installed, verify table configurations:
  ```bash
  sqlite3 data/metrics/edpm.db ".tables"
  ```
- **Expected Outcome**: The database file exists, grows incrementally as background polling proceeds, and contains structured tables (`metrics`, `expensive_queries`) storing historical records.
