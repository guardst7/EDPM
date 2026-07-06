#!/bin/bash
# ==============================================================================
# Enterprise Database Performance Monitor (EDPM)
# Automated Test Runner Script
# ==============================================================================

# Ensure script halts on errors during initialization
set -e

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Print colored messages
info() { echo -e "\e[34m[INFO]\e[0m $*"; }
success() { echo -e "\e[32m[SUCCESS]\e[0m $*"; }
error() { echo -e "\e[31m[ERROR]\e[0m $*"; }

info "Initializing EDPM Automated Testing Runner..."

# 1. Detect or activate virtual environment
VENV_DIR=""
if [ -d "venv" ]; then
    VENV_DIR="venv"
elif [ -d ".venv" ]; then
    VENV_DIR=".venv"
fi

if [ -n "$VENV_DIR" ]; then
    info "Activating existing virtual environment: $VENV_DIR"
    set +e
    source "$VENV_DIR/bin/activate"
    set -e
else
    error "No active virtual environment found. Please run ./start_backend.sh first to build the environment."
    exit 1
fi

# 2. Check for pytest installation
if ! command -v pytest &>/dev/null; then
    info "pytest is not found in the active environment. Installing dependencies..."
    pip install -r backend/requirements.txt
fi

# 3. Configure PYTHONPATH
export PYTHONPATH="$SCRIPT_DIR"

# 4. Run tests with pytest
info "Executing complete test suite (Backend Collectors & Frontend Integration/Integrity)..."
echo "--------------------------------------------------------------------------------"

# Run pytest passing down any command-line parameters (e.g., -v, -k, etc.)
pytest backend/tests/ "$@"

success "All test suites executed successfully!"
