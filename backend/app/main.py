"""
EDPM - Engine Database Performance Monitor
Main entry point script that orchestrates concurrent polling of database engines,
background continuous polling, and exposes FastAPI endpoints.
"""

import asyncio
import logging
import sys
from datetime import datetime, timezone
from typing import Dict, Any, List
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field # Ensure Field is imported if not already

# Add backend to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.app.config import settings, DBProfile
from backend.app.collectors.base import DatabaseMonitor
from backend.app.collectors.mysql import MySQLMonitor
from backend.app.collectors.postgres import PostgresMonitor
from backend.app.collectors.mssql import SQLServerMonitor
from backend.app.core.database import (
    async_init_db,
    async_save_metrics,
    async_save_expensive_queries,
    async_get_latest_metrics,
    async_get_historical_metrics,
    async_get_latest_expensive_queries,
    async_purge_old_data
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("edpm.orchestrator")


class DatabaseMonitorFactory:
    """Factory for creating database monitor instances based on type."""
    
    @staticmethod
    def create(profile: DBProfile) -> DatabaseMonitor:
        """Create the appropriate monitor instance based on the profile type."""
        engine_type = profile.engine.lower().strip()
        if engine_type == "mysql":
            return MySQLMonitor(profile)
        elif engine_type in ("postgres", "postgresql"):
            return PostgresMonitor(profile)
        elif engine_type in ("mssql", "sqlserver", "sql_server"):
            return SQLServerMonitor(profile)
        else:
            raise ValueError(f"Unsupported database type: {profile.engine}")


async def monitor_single(monitor: DatabaseMonitor) -> Dict[str, Any]:
    """
    Monitor a single database engine, collecting metrics and expensive queries.
    Returns a result dictionary with status and data.
    """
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
    
    # 1. If Mock Fallback is globally enabled, immediately generate mock data and short-circuit
    if settings.ALLOW_MOCK_FALLBACK:
        result["status"] = "mock"
        result["metrics"] = monitor.generate_mock_metrics()
        result["expensive_queries"] = monitor.generate_mock_expensive_queries()
        return result
        
    # 2. Mock Fallback is OFF: Strictly query the live database with zero simulated fallback
    try:
        # Ping the database first to verify reachability
        is_reachable = await asyncio.wait_for(monitor.ping(), timeout=2.0)
        
        if not is_reachable:
            result["status"] = "offline"
            result["error"] = "Database server is unreachable"
            result["metrics"] = {
                "cpu_utilization": 0.0,
                "memory_pct": 0.0,
                "active_connections": 0,
                "buffer_cache_hit_ratio": 0.0,
                "page_life_expectancy": 0
            }
            result["expensive_queries"] = []
            return result
            
        result["status"] = "live"
        
        # Collect live metrics from target database
        metrics = await asyncio.wait_for(monitor.collect_metrics(), timeout=4.0)
        result["metrics"] = metrics
        
        # Collect live expensive queries
        queries = await asyncio.wait_for(monitor.collect_expensive_queries(), timeout=4.0)
        result["expensive_queries"] = queries
        
    except asyncio.TimeoutError:
        error_msg = f"Timeout while monitoring '{monitor.profile.id}'"
        logger.error(error_msg)
        result["status"] = "offline"
        result["error"] = error_msg
        result["metrics"] = {
            "cpu_utilization": 0.0,
            "memory_pct": 0.0,
            "active_connections": 0,
            "buffer_cache_hit_ratio": 0.0,
            "page_life_expectancy": 0
        }
        result["expensive_queries"] = []
        
    except Exception as e:
        error_msg = f"Error monitoring '{monitor.profile.id}': {str(e)}"
        logger.error(error_msg, exc_info=True)
        result["status"] = "offline"
        result["error"] = error_msg
        result["metrics"] = {
            "cpu_utilization": 0.0,
            "memory_pct": 0.0,
            "active_connections": 0,
            "buffer_cache_hit_ratio": 0.0,
            "page_life_expectancy": 0
        }
        result["expensive_queries"] = []
    
    return result


async def poll_all_engines(profiles: List[DBProfile]) -> List[Dict[str, Any]]:
    """
    Poll all configured database engines concurrently.
    """
    tasks = []
    for profile in profiles:
        monitor = DatabaseMonitorFactory.create(profile)
        task = monitor_single(monitor)
        tasks.append(task)
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    processed_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Unexpected error for profile '{profiles[i].id}': {str(result)}")
            processed_results.append({
                "profile_id": profiles[i].id,
                "db_type": profiles[i].engine,
                "host": profiles[i].host,
                "port": profiles[i].port,
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "error",
                "metrics": {},
                "expensive_queries": [],
                "error": str(result)
            })
        else:
            processed_results.append(result)
    
    return processed_results


async def periodic_polling_loop():
    """Background loop that polls configured engines every 15 seconds and saves to SQLite."""
    while True:
        try:
            logger.info("Starting background periodic poll...")
            profiles_dict = settings.load_profiles()
            profiles = list(profiles_dict.values())
            
            if profiles:
                results = await poll_all_engines(profiles)
                for r in results:
                    profile_id = r["profile_id"]
                    timestamp = r["timestamp"]
                    metrics = r.get("metrics", {})
                    queries = r.get("expensive_queries", [])
                    
                if metrics:
                    try:
                        await async_save_metrics(profile_id, timestamp, metrics)
                    except Exception as db_err:
                        logger.error(f"Error saving metrics for profile {profile_id}: {db_err}", exc_info=True)
                if queries:
                    try:
                        await async_save_expensive_queries(profile_id, timestamp, queries)
                    except Exception as db_err:
                        logger.error(f"Error saving expensive queries for profile {profile_id}: {db_err}", exc_info=True)
                
                # Perform periodic purge based on settings
                try:
                    await async_purge_old_data(settings.RETENTION_DAYS)
                except Exception as db_err:
                    logger.error(f"Error purging old data: {db_err}", exc_info=True)
                
            logger.info("Background periodic poll completed.")
        except asyncio.CancelledError:
            logger.info("Background polling loop cancelled.")
            break
        except Exception as e:
            logger.error(f"Error in background polling loop: {e}", exc_info=True)
            
        await asyncio.sleep(15)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI startup and shutdown."""
    # Startup actions
    await async_init_db()
    # Start continuous background collection loop
    polling_task = asyncio.create_task(periodic_polling_loop())
    logger.info("Lifespan Startup: SQLite initialized and background polling started.")
    
    yield
    
    # Shutdown actions
    polling_task.cancel()
    try:
        await polling_task
    except asyncio.CancelledError:
        pass
    logger.info("Lifespan Shutdown: Background polling stopped.")


# Create the FastAPI App
app = FastAPI(
    title="EDPM Database Monitor API",
    description="Backend API for monitoring MySQL, PostgreSQL, and SQL Server performance",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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

@app.get("/api/config")
async def get_backend_config():
    return {
        "backend_host": settings.HOST,
        "backend_port": settings.PORT,
        "allow_mock_fallback": settings.ALLOW_MOCK_FALLBACK,
        "frontend_host": settings._load_config_value("frontend_host", "127.0.0.1"), # Expose frontend host/port
        "frontend_port": settings._load_config_value("frontend_port", 5173)
    }

@app.post("/api/settings")
async def update_system_settings(payload: SettingsUpdate):
    """Dynamically modify runtime settings."""
    settings.ALLOW_MOCK_FALLBACK = payload.allow_mock_fallback
    settings.save_config_value("allow_mock_fallback", payload.allow_mock_fallback) # Persist change
    return {"status": "success", "allow_mock_fallback": settings.ALLOW_MOCK_FALLBACK}


@app.get("/api/profiles")
async def get_profiles():
    """Lists all configured database connection profiles (passwords stripped)."""
    try:
        profiles_dict = settings.load_profiles()
        cleaned_profiles = []
        for p in profiles_dict.values():
            dump = p.model_dump()
            dump.pop("password", None)  # Clean sensitive info
            cleaned_profiles.append(dump)
        return cleaned_profiles
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load profiles: {str(e)}")


@app.post("/api/profiles")
async def add_profile(profile: DBProfile):
    """Saves or updates a database connection profile."""
    try:
        settings.save_profile(profile)
        return {"status": "success", "message": f"Profile '{profile.id}' saved successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save profile: {str(e)}")


@app.delete("/api/profiles/{profile_id}")
async def delete_profile(profile_id: str):
    """Deletes a database connection profile."""
    try:
        success = settings.delete_profile(profile_id)
        if success:
            return {"status": "success", "message": f"Profile '{profile_id}' deleted."}
        raise HTTPException(status_code=404, detail=f"Profile '{profile_id}' not found.")
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Failed to delete profile: {str(e)}")


@app.get("/api/metrics/latest")
async def get_latest_metrics():
    """Fetches the latest telemetry metrics for all database profiles."""
    try:
        latest = await async_get_latest_metrics()
        profiles_dict = settings.load_profiles()
        
        response = []
        for p_id, p in profiles_dict.items():
            profile_latest = latest.get(p_id, {})
            
            # If no data is currently in SQLite yet, fallback to default structure
            if not profile_latest:
                profile_latest = {
                    "profile_id": p_id,
                    "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "cpu_utilization": 0.0,
                    "memory_pct": 0.0,
                    "active_connections": 0,
                    "buffer_cache_hit_ratio": 0.0,
                "page_life_expectancy": 0
            }
            profile_latest["status"] = latest.get(p_id, {}).get("status", "offline") # Get status from latest metrics from DB

            response.append({
                "profile": {
                    "id": p.id,
                    "name": p.name,
                    "engine": p.engine,
                    "host": p.host,
                    "port": p.port
                },
                "status": profile_latest.get("status", "offline"), # Include status
                "metrics": {
                    "cpu_utilization": profile_latest.get("cpu_utilization", 0.0),
                    "memory_pct": profile_latest.get("memory_pct", 0.0),
                    "active_connections": profile_latest.get("active_connections", 0),
                    "buffer_cache_hit_ratio": profile_latest.get("buffer_cache_hit_ratio", 0.0),
                    "page_life_expectancy": profile_latest.get("page_life_expectancy", 0)
                },
                "timestamp": profile_latest.get("timestamp")
            })
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch latest metrics: {str(e)}")


@app.get("/api/metrics/historical")
async def get_historical_metrics(profile_id: str, limit: int = 50):
    """Fetches historical time-series metrics for chart rendering."""
    try:
        return await async_get_historical_metrics(profile_id, limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch historical metrics: {str(e)}")


@app.get("/api/queries/expensive")
async def get_latest_queries(profile_id: str, limit: int = 10):
    """Fetches the latest expensive queries captured for a specific engine."""
    try:
        return await async_get_latest_expensive_queries(profile_id, limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch expensive queries: {str(e)}")


@app.post("/api/trigger-poll")
async def trigger_poll():
    """Manually forces a synchronized background collection cycle across all engines."""
    try:
        profiles_dict = settings.load_profiles()
        profiles = list(profiles_dict.values())
        if profiles:
            results = await poll_all_engines(profiles)
            for r in results:
                profile_id = r["profile_id"]
                timestamp = r["timestamp"]
                metrics = r.get("metrics", {})
                queries = r.get("expensive_queries", [])
                
                if metrics:
                    await async_save_metrics(profile_id, timestamp, metrics)
                if queries:
                    await async_save_expensive_queries(profile_id, timestamp, queries)
            return {"status": "success", "message": "Manual poll completed.", "results_count": len(results)}
        return {"status": "error", "message": "No profiles found."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to trigger poll: {str(e)}")


def print_results(results: List[Dict[str, Any]]) -> None:
    """Print monitoring results in a formatted table (CLI output)."""
    print("\n" + "=" * 100)
    print(f"{'EDPM DATABASE MONITORING REPORT':^100}")
    print(f"{'Generated: ' + results[0]['timestamp'] if results else 'No data':^100}")
    print("=" * 100)
    
    for result in results:
        status_icon = {
            "live": "✓",
            "mock": "~",
            "error": "✗"
        }.get(result["status"], "?")
        
        status_label = result["status"].upper()
        print(f"\n  [{status_icon}] Profile: {result['profile_id']} ({result['db_type']}) - {status_label}")
        print(f"      Host: {result['host']}:{result['port']}")
        print(f"      {'-' * 80}")
        
        metrics = result.get("metrics", {})
        if metrics:
            print(f"      Metrics:")
            for key, value in metrics.items():
                formatted_value = f"{value:,.2f}" if isinstance(value, float) else value
                print(f"        - {key}: {formatted_value}")
        else:
            print(f"      Metrics: N/A")
        
        if result.get("error"):
            print(f"      Error: {result['error']}")
        
        queries = result.get("expensive_queries", [])
        if queries:
            print(f"      Top Expensive Queries:")
            for i, q in enumerate(queries, 1):
                print(f"        {i}. [{q['execution_count']} calls] {q['cpu_time_ms']}ms CPU | {q['logical_reads']:,} reads")
                print(f"           SQL: {q['query_text'][:80]}...")
        print(f"      {'-' * 80}")
    
    print("\n" + "=" * 100)


async def main() -> None:
    """CLI Entrypoint for the EDPM monitoring tool (Performs a single CLI poll cycle)."""
    logger.info("EDPM Database Performance Monitor CLI Starting...")
    try:
        await async_init_db()
    except Exception as e:
        logger.critical(f"Failed to initialize database: {e}")
        sys.exit(1) # Exit if DB can\'t be initialized
    
    try:
        profiles_dict = settings.load_profiles()
        profiles = list(profiles_dict.values())
        logger.info(f"Loaded {len(profiles)} database profile(s) from flat-file storage.")
    except Exception as e:
        logger.error(f"Failed to load database profiles: {e}")
        sys.exit(1)
    
    if not profiles:
        logger.warning("No database profiles found. Verify data/metrics/profiles.json.")
        sys.exit(1)
    
    logger.info("Starting concurrent database metrics collection...")
    
    start_time = datetime.now()
    results = await poll_all_engines(profiles)
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # Save CLI run results to SQLite to keep local database fresh
    for r in results:
        profile_id = r["profile_id"]
        timestamp = r["timestamp"]
        metrics = r.get("metrics", {})
        queries = r.get("expensive_queries", [])
        
        if metrics:
            await async_save_metrics(profile_id, timestamp, metrics)
        if queries:
            await async_save_expensive_queries(profile_id, timestamp, queries)
            
    print_results(results)
    
    logger.info(f"Monitoring cycle completed in {elapsed:.2f}s. CLI exiting.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        import uvicorn
        logger.info("Starting FastAPI Uvicorn Server...")
        uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=False)
    else:
        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            logger.info("Monitoring interrupted by user.")
            sys.exit(0)
