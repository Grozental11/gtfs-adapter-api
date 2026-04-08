#!/bin/bash
set -e

echo "╔══════════════════════════════════════════╗"
echo "║       GTFS Adapter API — Starting        ║"
echo "╚══════════════════════════════════════════╝"

# Check if database exists; if not, trigger initial data load
if [ ! -f "${DATABASE_PATH:-/data/gtfs.db}" ]; then
    echo "⏳ No database found. Running initial GTFS data ingestion..."
    python -m app.loader.cli refresh
    echo "✅ Initial data ingestion complete."
else
    echo "✅ Database found at ${DATABASE_PATH:-/data/gtfs.db}"
fi

echo "🚀 Starting API server..."
exec python -m uvicorn app.main:app \
    --host "${APP_HOST:-0.0.0.0}" \
    --port "${APP_PORT:-8080}" \
    --log-level "${APP_LOG_LEVEL:-info}"
