#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if docker compose version >/dev/null 2>&1; then
	DC=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
	DC=(docker-compose)
else
	echo "Error: neither 'docker compose' nor 'docker-compose' is available."
	exit 1
fi

cd "$PROJECT_DIR"

echo "Starting PostgreSQL database container..."
"${DC[@]}" up -d --wait db

echo "PostgreSQL is ready!"
echo "Host: localhost"
echo "Port: 5432"
echo "User: odoo"
echo "Database: odoo_app"
