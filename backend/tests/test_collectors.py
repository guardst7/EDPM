import pytest
import asyncio
from backend.app.config import settings, DBProfile
from backend.app.collectors.mysql import MySQLMonitor
from backend.app.collectors.postgres import PostgresMonitor
from backend.app.collectors.mssql import SQLServerMonitor

def test_settings_load_profiles():
    """
    Test that Settings loads standard profile templates.
    """
    profiles = settings.load_profiles()
    assert len(profiles) >= 3
    assert "srv_mysql_prod_01" in profiles
    assert "srv_postgres_prod_01" in profiles
    assert "srv_mssql_prod_01" in profiles

    mysql_profile = profiles["srv_mysql_prod_01"]
    assert mysql_profile.engine == "mysql"
    assert mysql_profile.port == 3306

def test_mysql_mock_metrics():
    """
    Test MySQLMonitor fallback mock metrics generation.
    """
    profile = DBProfile(
        id="test-mysql",
        name="Test MySQL",
        engine="mysql",
        host="127.0.0.1",
        port=3306,
        username="root",
        password=""
    )
    monitor = MySQLMonitor(profile)
    
    # Test ping failure (since DB is not running)
    assert asyncio.run(monitor.ping()) is False
    
    # Test mock metrics generation
    original_fallback = settings.ALLOW_MOCK_FALLBACK
    settings.ALLOW_MOCK_FALLBACK = True
    try:
        metrics = asyncio.run(monitor.collect_metrics())
        assert "cpu_utilization" in metrics
        assert "active_connections" in metrics
        assert "buffer_cache_hit_ratio" in metrics
        assert metrics["cpu_utilization"] >= 2.0
        
        # Test mock queries generation
        queries = asyncio.run(monitor.collect_expensive_queries())
        assert len(queries) > 0
        assert "query_text" in queries[0]
        assert queries[0]["execution_count"] > 0
    finally:
        settings.ALLOW_MOCK_FALLBACK = original_fallback

def test_postgres_mock_metrics():
    """
    Test PostgresMonitor fallback mock metrics generation.
    """
    profile = DBProfile(
        id="test-postgres",
        name="Test Postgres",
        engine="postgres",
        host="127.0.0.1",
        port=5432,
        username="postgres",
        password=""
    )
    monitor = PostgresMonitor(profile)
    
    # Test ping failure
    assert asyncio.run(monitor.ping()) is False
    
    # Test mock metrics
    original_fallback = settings.ALLOW_MOCK_FALLBACK
    settings.ALLOW_MOCK_FALLBACK = True
    try:
        metrics = asyncio.run(monitor.collect_metrics())
        assert "cpu_utilization" in metrics
        assert "active_connections" in metrics
        assert "buffer_cache_hit_ratio" in metrics
        
        # Test mock queries
        queries = asyncio.run(monitor.collect_expensive_queries())
        assert len(queries) > 0
    finally:
        settings.ALLOW_MOCK_FALLBACK = original_fallback

def test_mssql_mock_metrics():
    """
    Test SQLServerMonitor fallback mock metrics generation.
    """
    profile = DBProfile(
        id="test-mssql",
        name="Test MSSQL",
        engine="mssql",
        host="127.0.0.1",
        port=1433,
        username="sa",
        password=""
    )
    monitor = SQLServerMonitor(profile)
    
    # Test ping failure
    assert asyncio.run(monitor.ping()) is False
    
    # Test mock metrics
    original_fallback = settings.ALLOW_MOCK_FALLBACK
    settings.ALLOW_MOCK_FALLBACK = True
    try:
        metrics = asyncio.run(monitor.collect_metrics())
        assert "cpu_utilization" in metrics
        assert "active_connections" in metrics
        assert "buffer_cache_hit_ratio" in metrics
        assert "page_life_expectancy" in metrics
        
        # Test mock queries
        queries = asyncio.run(monitor.collect_expensive_queries())
        assert len(queries) > 0
    finally:
        settings.ALLOW_MOCK_FALLBACK = original_fallback
