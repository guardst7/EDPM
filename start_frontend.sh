#!/bin/bash
# ==============================================================================
# Enterprise Database Performance Monitor (EDPM)
# Frontend Application Web Server Startup Script
# ==============================================================================

# Ensure script halts on errors in early setup
set -e

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Print colored messages
info() { echo -e "\e[34m[INFO]\e[0m $*"; }
success() { echo -e "\e[32m[SUCCESS]\e[0m $*"; }
warn() { echo -e "\e[33m[WARN]\e[0m $*"; }
error() { echo -e "\e[31m[ERROR]\e[0m $*"; }

info "Starting EDPM Frontend web server setup..."

# 1. Verify frontend files exist
if [ ! -d "frontend" ] || [ ! -f "frontend/index.html" ]; then
    error "Frontend directory or frontend/index.html not found in $SCRIPT_DIR."
    exit 1
fi

# 2. Check for python3
if ! command -v python3 &>/dev/null; then
    error "python3 is not installed or not in PATH. Please install Python 3 to run the static server."
    exit 1
fi

info "Launching native Python HTTP static web server..."
info "Serving files from: ./frontend"
success "Frontend is now available at: http://127.0.0.1:${FRONTEND_PORT:-5173}"
echo "Press Ctrl+C to stop the frontend server."
echo "--------------------------------------------------------------------------------"

# A human commented out the npm server. Don't use NPM web server right now. It breaks the front end. 
#HOST=127.0.0.1 npm run dev
# A human added the Python built-in HTTP server module. It honors the port configuration.
python3 -m http.server ${FRONTEND_PORT:-5173} --directory frontend --bind 127.0.0.1
