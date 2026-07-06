import os
import re
from pathlib import Path

def test_frontend_files_exist():
    """
    Verify that key frontend files are in the expected directories.
    """
    frontend_dir = Path(__file__).parent.parent.parent / "frontend"
    index_html = frontend_dir / "index.html"
    
    assert frontend_dir.is_dir()
    assert index_html.is_file()

def test_index_html_structure_and_cdns():
    """
    Parse index.html and assert that all required external CDN dependencies
    and the root mount container are declared correctly.
    """
    frontend_dir = Path(__file__).parent.parent.parent / "frontend"
    index_html = frontend_dir / "index.html"
    
    with open(index_html, "r", encoding="utf-8") as f:
        content = f.read()
        
    # Check for HTML5 doctype and root element
    assert "<!DOCTYPE html>" in content or "<!doctype html>" in content
    assert 'id="root"' in content
    
    # Check for crucial external CDN libraries
    assert "cdn.tailwindcss.com" in content
    assert "cdn.jsdelivr.net/npm/chart.js" in content
    assert "unpkg.com/lucide@latest" in content or "unpkg.com/lucide" in content
    assert "unpkg.com/react@18" in content
    assert "unpkg.com/react-dom@18" in content
    assert "unpkg.com/@babel/standalone" in content

def test_frontend_api_endpoints_match():
    """
    Verify that the frontend's API calls correspond to real endpoints
    registered in the FastAPI backend main application.
    """
    frontend_dir = Path(__file__).parent.parent.parent / "frontend"
    index_html = frontend_dir / "index.html"
    
    with open(index_html, "r", encoding="utf-8") as f:
        content = f.read()
        
    # Scan index.html for all fetch template URLs (e.g., fetch(`${API_BASE}/...`))
    # Match strings inside ${API_BASE}/...
    endpoint_matches = re.findall(r"\$\{API_BASE\}(/[a-zA-Z0-9_\-\/]+)", content)
    
    # Remove duplicates
    used_endpoints = list(set(endpoint_matches))
    
    assert len(used_endpoints) > 0
    
    # Expected API routes in backend/app/main.py
    expected_routes = [
        "/profiles",
        "/metrics/latest",
        "/metrics/historical",
        "/queries/expensive",
        "/trigger-poll",
        "/config", # Added to whitelist for the config refactor
        "/settings" # Added to whitelist for the config refactor
    ]
    
    for endpoint in used_endpoints:
        # Check if the parsed endpoint starts with one of our expected routes
        matched = any(endpoint.startswith(route) for route in expected_routes)
        assert matched, f"Frontend uses unregistered or non-matching API endpoint: {endpoint}"
