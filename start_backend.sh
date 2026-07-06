#!/bin/bash
# ==============================================================================
# Enterprise Database Performance Monitor (EDPM)
# Backend Application Startup Script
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

info "Starting EDPM Backend setup and launch sequence..."

# 1. Environment configuration check
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        info "No .env file found. Copying from .env.example..."
        cp .env.example .env
        success "Created .env file."
    else
        warn "Neither .env nor .env.example was found. Proceeding with system defaults."
    fi
fi

# 2. Virtual environment detection and setup
VENV_DIR=""
if [ -d "venv" ]; then
    VENV_DIR="venv"
elif [ -d ".venv" ]; then
    VENV_DIR=".venv"
fi

if [ -n "$VENV_DIR" ]; then
    info "Found existing virtual environment: $VENV_DIR"
    # Disable exit-on-error during activation to avoid issues in some shells
    set +e
    source "$VENV_DIR/bin/activate"
    set -e
else
    info "No Python virtual environment detected. Creating one now..."
    if ! command -v python3 &>/dev/null; then
        error "python3 is not installed or not in PATH. Please install Python 3."
        exit 1
    fi
    
    python3 -m venv venv
    VENV_DIR="venv"
    success "Created virtual environment in ./venv"
    
    info "Activating virtual environment..."
    set +e
    source venv/bin/activate
    set -e
    
    info "Upgrading pip and installing requirements from backend/requirements.txt..."
    pip install --upgrade pip
    if [ -f "backend/requirements.txt" ]; then
        pip install -r backend/requirements.txt
        success "All dependencies installed successfully."
    else
        warn "backend/requirements.txt not found. Cannot auto-install dependencies."
    fi
fi

# 3. Start Python Backend Application
# Ensure the root directory is in the PYTHONPATH so that backend modules can be imported
export PYTHONPATH="$SCRIPT_DIR"

# If arguments are passed to this script, pass them to main.py; otherwise, default to "serve"
ARGS="${@:-serve}"

info "Launching EDPM Backend with arguments: $ARGS"
echo "--------------------------------------------------------------------------------"

# Run python backend
python backend/app/main.py $ARGS
