import asyncio
import httpx
import os
import sys
import time

DEFAULT_BACKEND_HOST = os.environ.get("BACKEND_HOST", "127.0.0.1")
DEFAULT_BACKEND_PORT = int(os.environ.get("BACKEND_PORT", 8001))
API_BASE_URL = f"http://{DEFAULT_BACKEND_HOST}:{DEFAULT_BACKEND_PORT}/api"
REFRESH_INTERVAL_SECONDS = 5

async def fetch_data(endpoint: str):
    """Fetches data from the backend API endpoint."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{API_BASE_URL}/{endpoint}", timeout=10)
            response.raise_for_status()
            return response.json()
    except httpx.RequestError as exc:
        return {"error": f"Network or HTTP error fetching {exc.request.url}: {exc}"}
    except httpx.HTTPStatusError as exc:
        return {"error": f"HTTP status error for {exc.request.url}: {exc.response.status_code}"}
    except Exception as e:
        return {"error": f"An unexpected error occurred: {e}"}

def format_status(status: str) -> str:
    """Returns status text."""
    if status == "live":
        return "ONLINE"
    elif status == "mock":
        return "DEMO MODE"
    elif status == "offline":
        return "OFFLINE"
    return "UNKNOWN"

def print_dashboard(profiles_data, latest_metrics, selected_profile_id):
    """Prints a standard terminal ASCII dashboard."""
    print("=" * 80)
    print("                      EDPM CLI DATABASE MONITOR DASHBOARD")
    print("=" * 80)
    
    # 1. Database Engines
    print("\n[ Database Engines ]")
    print("-" * 80)
    print(f"{'Engine ID':<25} | {'Engine Name':<30} | {'Status':<12}")
    print("-" * 80)
    
    if isinstance(profiles_data, dict) and "error" in profiles_data:
        print(f"Error loading profiles: {profiles_data['error']}")
    elif not profiles_data:
        print("No database profiles configured.")
    else:
        for p in profiles_data:
            p_id = p.get("id", "N/A")
            name = p.get("name", "N/A")
            status = p.get("status", "unknown").lower()
            
            # Match status from latest metrics if available
            if isinstance(latest_metrics, list):
                match = next((m for m in latest_metrics if m.get("profile", {}).get("id") == p_id), None)
                if match:
                    status = match.get("status", "unknown").lower()
            
            status_str = format_status(status)
            selector_marker = "=>" if p_id == selected_profile_id else "  "
            print(f"{selector_marker} {p_id:<22} | {name:<30} | {status_str:<12}")
    print("-" * 80)

    # 2. Find selected profile metrics
    selected_metrics = None
    if isinstance(latest_metrics, list):
        selected_metrics = next((m for m in latest_metrics if m.get("profile", {}).get("id") == selected_profile_id), None)
    
    print("\n[ Selected Database Key Metrics ]")
    print("-" * 80)
    if not selected_metrics:
        print("No metrics available for the selected profile.")
    elif "error" in selected_metrics:
        print(f"Error loading metrics: {selected_metrics['error']}")
    else:
        metrics = selected_metrics.get("metrics", {})
        ts = selected_metrics.get("timestamp", "N/A")
        print(f"Timestamp: {ts}")
        print(f"  - Host CPU Utilization:     {metrics.get('cpu_utilization', 0.0):.1f}%")
        print(f"  - Active Connections:       {metrics.get('active_connections', 0):,}")
        print(f"  - Buffer Cache Hit Ratio:   {metrics.get('buffer_cache_hit_ratio', 0.0):.2f}%")
        print(f"  - Page Life Expectancy:     {metrics.get('page_life_expectancy', 0)}s")
    print("-" * 80)

async def main_dashboard():
    """Main loop to refresh the console output."""
    selected_profile_id = None
    while True:
        # Clear screen (cross-platform)
        os.system('cls' if os.name == 'nt' else 'clear')
        
        # 1. Fetch profiles
        profiles_data = await fetch_data("profiles")
        
        # 2. Fetch latest metrics
        latest_metrics = await fetch_data("metrics/latest")
        
        # Determine selected profile
        if isinstance(profiles_data, list) and profiles_data:
            if selected_profile_id is None or not any(p.get("id") == selected_profile_id for p in profiles_data):
                selected_profile_id = profiles_data[0].get("id")
        
        print_dashboard(profiles_data, latest_metrics, selected_profile_id)
        
        print(f"\nRefreshing in {REFRESH_INTERVAL_SECONDS} seconds... Press Ctrl+C to stop.")
        await asyncio.sleep(REFRESH_INTERVAL_SECONDS)

if __name__ == "__main__":
    try:
        asyncio.run(main_dashboard())
    except KeyboardInterrupt:
        print("\nCLI Dashboard stopped by user.")
