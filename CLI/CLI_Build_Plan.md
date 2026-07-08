# CLI Application Build Plan: EDPM_CLI.py

## 1. Problem Statement

The current frontend dashboard (served via `frontend/index.html`) is experiencing issues with accurately displaying database engine statuses, often showing a blank or incorrect state. This makes it difficult to ascertain the true operational status of the backend data collection. To aid in troubleshooting and provide a reliable view of backend data, a standalone Python CLI application is needed. This CLI tool will bypass frontend rendering complexities and directly fetch and display data, including connection statuses and metrics, in a terminal-based dashboard.

## 2. Technical Details of the Implementation

The `EDPM_CLI.py` application will be a Python-based command-line interface that interacts directly with the EDPM backend API. It will leverage the `httpx` (or `requests`) library for making HTTP requests to the FastAPI backend and the `rich` library for creating a visually appealing and structured terminal dashboard.

**Key Components:**

*   **Configuration**: The CLI will read backend host and port from environment variables or a configuration file (e.g., `config/settings.json`) to connect to the correct backend instance.
*   **API Client**: A dedicated module or class for interacting with the backend API endpoints (`/api/profiles`, `/api/metrics/latest`, `/api/metrics/historical`, `/api/queries/expensive`). This client will handle HTTP requests and basic error checking.
*   **Data Presentation Layer**: Utilizes `rich` to render the fetched data. This includes:
    *   **Dashboard Layout**: Using `rich.layout` or `rich.panel` to structure the display into sections for profiles, metrics, and queries.
    *   **Status Indicators**: Displaying the `status` (live, mock, offline) for each database engine with appropriate colors (green for live, yellow for mock, red for offline/error).
    *   **Metrics Tables**: Presenting key metrics (CPU, Memory, Connections, Cache Hit Ratio, Page Life Expectancy) in a clear, formatted table.
    *   **Query Tables**: Displaying resource-intensive queries with their execution counts, CPU time, and logical reads.
*   **Error Handling**: Gracefully handle network errors, API errors (e.g., 500 Internal Server Error from backend), and data parsing issues, displaying informative messages to the user without crashing the CLI application.
*   **Auto-Refresh**: Implement an auto-refresh mechanism to periodically update the displayed data, mirroring the dynamic nature of the web dashboard.

## 3. Step-by-Step Implementation & Validation Plan

### Phase 1: Setup and Basic Structure
1.  **Create Directory and Files**: Ensure `CLI/` directory exists with `EDPM_CLI.py` and `tests/test_cli_dashboard.py`.
2.  **Initial CLI Script**: Create a basic `EDPM_CLI.py` that can print "Hello, CLI!" to confirm execution.

### Phase 2: API Client Development
3.  **Install Dependencies**: Add `httpx` (or `requests`) and `rich` to a `requirements.txt` specifically for the CLI, or ensure they are available in the shared environment.
4.  **Implement API Client**: Create functions to:
    *   `fetch_profiles()`: Retrieve database profiles.
    *   `fetch_latest_metrics()`: Get latest metrics for all profiles.
    *   `fetch_historical_metrics(profile_id)`: Get historical metrics for a specific profile.
    *   `fetch_expensive_queries(profile_id)`: Get expensive queries for a specific profile.
    *   Implement error handling for network issues and non-200 HTTP responses.

### Phase 3: Dashboard UI Development (using `rich`)
5.  **Main Display Loop**: Create a loop that:
    *   Clears the console.
    *   Fetches updated data from the API.
    *   Renders the dashboard sections.
    *   Pauses for a configurable refresh interval.
6.  **Render Profiles**: Display a list of profiles, showing their name, host:port, and crucially, their `status`.
    *   Use `rich.text.Text` to apply colors (green for `live`, red for `offline`/`error`, yellow for `mock`).
7.  **Render Metrics**: For the selected profile, display key metrics using `rich.table` or `rich.panel`.
8.  **Render Expensive Queries**: Display a table of expensive queries.

### Phase 4: Integration and Refinements
9.  **Error Handling in Display**: Ensure that if API calls fail or data is missing, the dashboard displays user-friendly error messages or "N/A" instead of crashing.
10. **Command-line Arguments**: Use `argparse` (or `typer`) for basic CLI arguments, e.g., to specify backend host/port, refresh interval, or a specific profile to view.

### Phase 5: Testing
11. **Unit Tests for API Client**: Write tests for each API client function to ensure it handles success and error cases correctly.
12. **Integration Tests for Dashboard**: Write tests to verify that the dashboard renders correctly with mock data inputs for various statuses.
13. **Manual Verification**: Run the CLI application and confirm it behaves as expected under different backend conditions (running, stopped, mock mode).

## 4. Summary for Lazy Human

We´re building a simple, text-based app you can run in your terminal. It will connect directly to the backend to grab all the database information (like if it´s online, how busy it is, and slow queries) and show it neatly in the terminal. This is just for us, to help figure out why the main web dashboard isn´t working right. Think of it as a special peek behind the scenes. We´ll make sure it can handle errors so it doesn´t crash, and we´ll test it thoroughly to make sure it gives us accurate info.