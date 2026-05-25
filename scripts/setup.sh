#!/usr/bin/env bash
set -euo pipefail

echo "Installing CriticalCareAgent in dev mode..."
pip install -e ".[dev]"

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example — fill in your API keys."
fi

mkdir -p data
echo "Setup complete. Run 'make test' to verify."
