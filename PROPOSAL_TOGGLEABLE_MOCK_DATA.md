# Design Proposal: Toggleable Mock Data Fallback

This proposal details the design and implementation steps required to introduce a toggleable configuration setting for the mock-data fallback feature in the Engine Database Performance Monitor (EDPM). 

As noted, defaulting to mock data when a database server is unreachable can mislead a database administrator into believing a system is healthy. To prevent this, we propose adding a configurable toggle that defaults to **strict mode** (raising real connection errors and marking the engine as offline) but allows **mock mode** to be explicitly turned on for testing and demonstration purposes.

---

## Architecture Overview

We will introduce a setting, `ALLOW_MOCK_FALLBACK`, which defaults to `False`. 
*   **When `ALLOW_MOCK_FALLBACK = False` (Strict Mode):** If a database server goes offline, the system records it as `OFFLINE`/`ERROR`, stores no dummy metrics, and propagates the connection error directly to the frontend.
*   **When `ALLOW_MOCK_FALLBACK = True` (Mock/Demo Mode):** The system maintains the current behavior, gracefully generating simulated metrics to allow safe testing/demonstrations.

```
                  +--------------------------------+
                  |  Database Connection Attempt   |
                  +---------------+----------------+
                                  |
                                  v
                       [Is Connection Successful?]
                         /                  \
                    (Yes)                    (No)
                      /                        \
                     v                          v
             [Collect Live Data]       [Check ALLOW_MOCK_FALLBACK]
                                        /                       \
                                     (True)                   (False)
                                      /                           \
                                     v                             v
                         [Generate Mock Metrics]          [Mark Profile OFFLINE]
                         [Save Dummy to SQLite]           [Propagate Conn Error]
```

---

## Proposed Technical Changes

### 1. Update Configuration Model (`backend/app/config.py`)

Add the `ALLOW_MOCK_FALLBACK` configuration variable to the `Settings` class using Pydantic, defaulting to `False` for administrative safety:

```python
class Settings(BaseSettings):
    # Existing settings...
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    DEBUG_MODE: bool = True
    STORAGE_DIRECTORY: str = "./data/metrics"
    RETENTION_DAYS: int = 7
    
    # NEW: Toggle to determine whether unreachable databases should fall back to mock metrics
    ALLOW_MOCK_FALLBACK: bool = False  # Default to False for production safety
```

This allows users to easily toggle the option in their `.env` file:
```bash
# .env
ALLOW_MOCK_FALLBACK=true  # Switch to true for local testing/demo purposes
```

---

### 2. Update Collectors (e.g., `backend/app/collectors/mysql.py`)

Modify database collectors to inspect `settings.ALLOW_MOCK_FALLBACK` inside their try-except blocks. If the toggle is disabled, they will re-raise the connection exception instead of silently returning mock data.

```python
from backend.app.config import settings  # Import central settings

class MySQLMonitor(DatabaseMonitor):
    # ...
    async def collect_metrics(self) -> Dict[str, Any]:
        def _sync_collect():
            conn = None
            try:
                conn = self._get_connection()
                # ... try actual performance schema queries ...
                return metrics
            except Exception as e:
                # NEW: Conditionally fall back only if configured
                if settings.ALLOW_MOCK_FALLBACK:
                    return self.generate_mock_metrics()
                raise e  # Propagate error so orchestrator knows the server is down
            finally:
                if conn:
                    conn.close()
        return await asyncio.to_thread(_sync_collect)
```

The exact same pattern will be applied to `collect_expensive_queries()` and duplicate logic in `postgres.py` and `mssql.py`.

---

### 3. Update Orchestrator (`backend/app/main.py`)

Update the monitoring manager to handle connection errors properly when mock fallbacks are disabled. When a server goes down, we will mark its status as `OFFLINE` and record empty/zeroed metrics to signify downtime.

```python
async def monitor_single(monitor: DatabaseMonitor) -> Dict[str, Any]:
    result = {
        "profile_id": monitor.profile.id,
        "db_type": monitor.profile.engine,
        "host": monitor.profile.host,
        "port": monitor.profile.port,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "unknown",
        "metrics": {},
        "expensive_queries": [],
        "error": None
    }
    
    try:
        # Check connection ping
        is_reachable = await asyncio.wait_for(monitor.ping(), timeout=2.0)
        
        if not is_reachable:
            if settings.ALLOW_MOCK_FALLBACK:
                result["status"] = "mock"
            else:
                # NEW: Strict mode handling
                result["status"] = "offline"
                result["error"] = "Database server is unreachable"
                # Do not poll further if unreachable
                return result
        else:
            result["status"] = "live"
        
        # Collect metrics and queries...
        
    except Exception as e:
        error_msg = f"Error monitoring '{monitor.profile.id}': {str(e)}"
        logger.error(error_msg)
        result["error"] = error_msg
        
        if settings.ALLOW_MOCK_FALLBACK:
            result["status"] = "error"  # Falls back to mock in try-except of collector
            result["metrics"] = monitor.generate_mock_metrics()
            result["expensive_queries"] = monitor.generate_mock_expensive_queries()
        else:
            # NEW: Strict mode records downtime status
            result["status"] = "offline"
            result["metrics"] = {
                "cpu_utilization": 0.0,
                "memory_pct": 0.0,
                "active_connections": 0,
                "buffer_cache_hit_ratio": 0.0,
                "page_life_expectancy": 0
            }
            result["expensive_queries"] = []
            
    return result
```

---

### 4. Create Settings Control API Endpoint

We can introduce API endpoints to view and toggle system settings on-the-fly without restarting the backend server.

```python
class SettingsUpdate(BaseModel):
    allow_mock_fallback: bool

@app.get("/api/settings")
async def get_system_settings():
    """Retrieve current system settings."""
    return {
        "allow_mock_fallback": settings.ALLOW_MOCK_FALLBACK,
        "debug_mode": settings.DEBUG_MODE,
        "retention_days": settings.RETENTION_DAYS
    }

@app.post("/api/settings")
async def update_system_settings(payload: SettingsUpdate):
    """Dynamically modify runtime settings."""
    settings.ALLOW_MOCK_FALLBACK = payload.allow_mock_fallback
    return {"status": "success", "allow_mock_fallback": settings.ALLOW_MOCK_FALLBACK}
```

---

### 5. Enhance Frontend UI Dashboard (`frontend/index.html`)

To ensure database administrators always have full visibility and can immediately identify unreachable databases, the frontend will dynamically update its connection status indicator indicators:

1.  **Dynamic Connection Status Indicator (Green vs. Red Dot):**
    *   **ONLINE Status:** If the engine is healthy and reachable, the status indicator next to the database name displays a pulsing green light (implemented in CSS/Tailwind using `bg-green-500` with `bg-green-400` ping effects).
    *   **OFFLINE Status:** If a database becomes unreachable and `ALLOW_MOCK_FALLBACK = false`, the connection indicator immediately changes to a **pulsing red dot** (using `bg-red-500` with an accompanying `bg-red-400` pulse/ping animation) along with an explicit **"OFFLINE"** text label.
2.  **Strict Status Indicators:** If an engine's latest metrics return status `"offline"`, display a prominent red **"OFFLINE" / "UNREACHABLE"** badge on its dashboard tab. Disable chart updates and gray out metrics fields to clearly show that the database is down.
3.  **Global Simulation Toggle:** Add a status bar or settings panel with a toggle switch labeled **"Demo / Mock Fallback"**. Clicking the toggle will fire a `POST` request to `/api/settings` to dynamically toggle the behavior on the backend.
4.  **Hark/Warning Badge:** When mock fallback is enabled globally, show a persistent orange notification banner at the top of the dashboard: 
    *   ⚠️ *Demo Mode Active: Offline servers are currently falling back to simulated data.*

---

## Benefits of this Design

1.  **Administrative Safety (Strict Default):** By defaulting `ALLOW_MOCK_FALLBACK` to `False`, the software behaves as a reliable monitoring tool. If a database server goes down, the administrator will instantly see a real `OFFLINE` status instead of misleading mock parameters.
2.  **Retained Sandbox Utility:** Developers and sales representatives can still use the mock-data fallback for local demonstrations and validation testing simply by toggling a setting.
3.  **Runtime Flexibility:** Introducing the settings API allows on-the-fly toggling, eliminating the need to modify environment variables or restart backend service daemons.
