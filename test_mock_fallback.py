import os
import sys
import pytest
from fastapi.testclient import TestClient

# Add workspace directory to sys.path to allow correct imports
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.app.main import app
from backend.app.config import settings

def test_allow_mock_fallback_toggle_flow():
    client = TestClient(app)

    # Make sure we store original setting to revert after test
    original_setting = settings.ALLOW_MOCK_FALLBACK

    try:
        # =====================================================================
        # TEST CASE 1: Toggle is ON (allow_mock_fallback: true)
        # =====================================================================
        # Update settings via API
        response = client.post("/api/settings", json={"allow_mock_fallback": True})
        assert response.status_code == 200
        assert response.json()["status"] == "success"
        assert response.json()["allow_mock_fallback"] is True
        assert settings.ALLOW_MOCK_FALLBACK is True

        # Trigger manual polling cycle via API
        poll_response = client.post("/api/trigger-poll")
        assert poll_response.status_code == 200
        assert poll_response.json()["status"] == "success"

        # Fetch latest metrics via API
        metrics_response = client.get("/api/metrics/latest")
        assert metrics_response.status_code == 200
        metrics_data = metrics_response.json()
        assert len(metrics_data) > 0

        # Since mock fallback is ON, the profiles should have been generated as mock data
        # Let's verify we have non-zero populated metrics
        for entry in metrics_data:
            # When ALLOW_MOCK_FALLBACK is True, monitor_single sets results to mock/generates mock metrics
            # Note: in sqlite, the status is not saved directly as a field in metrics, 
            # but metrics have been successfully populated with non-zero mock values.
            metrics = entry["metrics"]
            assert metrics["cpu_utilization"] > 0 or metrics["active_connections"] > 0 or metrics["buffer_cache_hit_ratio"] > 0

        # =====================================================================
        # TEST CASE 2: Toggle is OFF (allow_mock_fallback: false)
        # =====================================================================
        # Update settings via API
        response = client.post("/api/settings", json={"allow_mock_fallback": False})
        assert response.status_code == 200
        assert response.json()["status"] == "success"
        assert response.json()["allow_mock_fallback"] is False
        assert settings.ALLOW_MOCK_FALLBACK is False

        # Trigger manual polling cycle via API
        poll_response = client.post("/api/trigger-poll")
        assert poll_response.status_code == 200
        assert poll_response.json()["status"] == "success"

        # Fetch latest metrics via API
        metrics_response = client.get("/api/metrics/latest")
        assert metrics_response.status_code == 200
        metrics_data = metrics_response.json()
        assert len(metrics_data) > 0

        # Since real databases are NOT running on the test machine, and mock fallback is OFF,
        # we expect all metrics to be strictly cleared/initialized to zero, and status offline.
        # Let's verify that no mock/simulated values are generated or stored.
        for entry in metrics_data:
            metrics = entry["metrics"]
            assert metrics["cpu_utilization"] == 0.0
            assert metrics["active_connections"] == 0
            assert metrics["buffer_cache_hit_ratio"] == 0.0
            assert metrics["page_life_expectancy"] == 0

    finally:
        # Revert back to original setting
        settings.ALLOW_MOCK_FALLBACK = original_setting
        settings.save_config_value("allow_mock_fallback", original_setting)

if __name__ == "__main__":
    # If run directly as a script, execute the test flow
    print("Running programmatic validation test for Allow Mock Fallback toggle...")
    test_allow_mock_fallback_toggle_flow()
    print("SUCCESS: Toggle works programmatically as expected!")
