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

echo "Starting Brocode Barbershop ERP stack (PostgreSQL + Odoo)..."
"${DC[@]}" up -d --wait db
"${DC[@]}" up -d web

echo "Services started successfully!"
echo "Odoo Web: http://localhost:8069"
echo "PostgreSQL Port: 5432"
echo "Database Name: odoo_app"
