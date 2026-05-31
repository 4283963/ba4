#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "Starting Track Analysis Engine"
echo "=========================================="

mkdir -p "$PROJECT_DIR/shared/uploads"
mkdir -p "$PROJECT_DIR/shared/results"
mkdir -p "$PROJECT_DIR/logs"

echo "Starting Python Analysis Service (in background)..."
cd "$PROJECT_DIR/scripts"
bash start_python.sh > "$PROJECT_DIR/logs/python.log" 2>&1 &
PYTHON_PID=$!
echo "Python service PID: $PYTHON_PID"

echo "Waiting for Python service to start..."
sleep 5

echo "Starting Go Task Distribution Service (in background)..."
bash start_go.sh > "$PROJECT_DIR/logs/go.log" 2>&1 &
GO_PID=$!
echo "Go service PID: $GO_PID"

echo ""
echo "=========================================="
echo "Both services started!"
echo "=========================================="
echo "Go service:     http://localhost:8080"
echo "Python service: http://localhost:8081"
echo ""
echo "Log files:"
echo "  Go:     $PROJECT_DIR/logs/go.log"
echo "  Python: $PROJECT_DIR/logs/python.log"
echo ""
echo "To stop services, run: scripts/stop_all.sh"
echo "To check status, run:  scripts/status.sh"
echo "=========================================="

echo "$PYTHON_PID" > "$PROJECT_DIR/logs/python.pid"
echo "$GO_PID" > "$PROJECT_DIR/logs/go.pid"

wait $PYTHON_PID $GO_PID
