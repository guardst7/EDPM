#!/bin/bash
# ==============================================================================
# Enterprise Database Performance Monitor (EDPM)
# CLI Dashboard Application Startup Script
# ==============================================================================

# Ensure script halts on errors in early setup
set -e

# Get the directory where this script is located (the CLI directory)
CLI_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Get the root directory of the repository
ROOT_DIR="$(cd "$CLI_DIR/.." && pwd)"

# Print colored messages
info() { echo -e "\e[34m[INFO]\e[0m $*"; }
success() { echo -e "\e[32m[SUCCESS]\e[0m $*"; }
error() { echo -e "\e[31m[ERROR]\e[0m $*"; }

# Detect virtual environment in root dir
VENV_DIR=""
if [ -d "$ROOT_DIR/venv" ]; then
    VENV_DIR="$ROOT_DIR/venv"
elif [ -d "$ROOT_DIR/.venv" ]; then
    VENV_DIR="$ROOT_DIR/.venv"
fi

if [ -n "$VENV_DIR" ]; then
    info "Found virtual environment: $VENV_DIR"
    set +e
    source "$VENV_DIR/bin/activate"
    set -e
fi

info "Launching EDPM CLI Dashboard..."

# Verify python3 is installed
if ! command -v python3 &>/dev/null; then
    error "python3 is not installed or not in PATH."
    exit 1
fi

# Set python path to root directory to allow internal module imports
export PYTHONPATH="$ROOT_DIR"

# Run the terminal application
python3 "$CLI_DIR/EDPM_CLI.py"
