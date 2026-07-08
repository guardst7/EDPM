import pytest
import httpx
from httpx import RequestError, HTTPStatusError
from unittest.mock import AsyncMock, patch, MagicMock
from CLI.EDPM_CLI import (
    fetch_data,
    main_dashboard,
    API_BASE_URL,
    REFRESH_INTERVAL_SECONDS,
    format_status,
    print_dashboard
)
import asyncio
from datetime import datetime, timezone

@pytest.fixture
def mock_httpx_get():
    """Mocks httpx.AsyncClient.get for API calls."""
    with patch("httpx.AsyncClient.get") as mock_get:
        yield mock_get

@pytest.mark.asyncio
async def test_fetch_data_success(mock_httpx_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json = MagicMock(return_value={"data": "test"})
    mock_httpx_get.return_value = mock_response

    result = await fetch_data("test_endpoint")
    assert result == {"data": "test"}
    mock_httpx_get.assert_called_once_with(f"{API_BASE_URL}/test_endpoint", timeout=10)

@pytest.mark.asyncio
async def test_fetch_data_http_error(mock_httpx_get):
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.json = MagicMock(return_value={"detail": "Not Found"})
    mock_response.raise_for_status.side_effect = HTTPStatusError(
        "Not Found", request=httpx.Request("GET", "http://test.com"), response=mock_response
    )
    mock_httpx_get.return_value = mock_response

    result = await fetch_data("non_existent")
    assert "HTTP status error" in result["error"]

@pytest.mark.asyncio
async def test_fetch_data_network_error(mock_httpx_get):
    mock_httpx_get.side_effect = RequestError(
        "Connection refused", request=httpx.Request("GET", "http://test.com")
    )

    result = await fetch_data("some_endpoint")
    assert "Network or HTTP error" in result["error"]

def test_format_status():
    assert format_status("live") == "ONLINE"
    assert format_status("mock") == "DEMO MODE"
    assert format_status("offline") == "OFFLINE"
    assert format_status("unknown") == "UNKNOWN"

def test_print_dashboard(capsys):
    profiles_data = [
        {"id": "srv_mysql_prod_01", "name": "MySQL Prod", "status": "live"}
    ]
    latest_metrics = [
        {
            "profile": {"id": "srv_mysql_prod_01"},
            "metrics": {
                "cpu_utilization": 12.3,
                "active_connections": 10,
                "buffer_cache_hit_ratio": 98.5,
                "page_life_expectancy": 4000
            },
            "status": "live",
            "timestamp": "2026-07-06T10:00:00Z"
        }
    ]
    
    print_dashboard(profiles_data, latest_metrics, "srv_mysql_prod_01")
    captured = capsys.readouterr()
    
    assert "EDPM CLI DATABASE MONITOR DASHBOARD" in captured.out
    assert "srv_mysql_prod_01" in captured.out
    assert "MySQL Prod" in captured.out
    assert "ONLINE" in captured.out
    assert "12.3%" in captured.out
    assert "10" in captured.out
    assert "98.50%" in captured.out
    assert "4000s" in captured.out

@pytest.mark.asyncio
async def test_main_dashboard_loop_ends_on_sleep():
    with patch("CLI.EDPM_CLI.fetch_data") as mock_fetch:
        mock_fetch.side_effect = [
            [], # profiles
            []  # latest metrics
        ]
        with patch("asyncio.sleep", side_effect=asyncio.CancelledError):
            with pytest.raises(asyncio.CancelledError):
                await main_dashboard()
