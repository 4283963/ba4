#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "Stopping Track Analysis Engine"
echo "=========================================="

if [ -f "$PROJECT_DIR/logs/go.pid" ]; then
    GO_PID=$(cat "$PROJECT_DIR/logs/go.pid")
    if kill -0 $GO_PID 2>/dev/null; then
        echo "Stopping Go service (PID: $GO_PID)..."
        kill $GO_PID
        sleep 2
        if kill -0 $GO_PID 2>/dev/null; then
            echo "Force killing Go service..."
            kill -9 $GO_PID
        fi
        echo "Go service stopped."
    else
        echo "Go service not running."
    fi
    rm -f "$PROJECT_DIR/logs/go.pid"
else
    echo "Go PID file not found."
fi

if [ -f "$PROJECT_DIR/logs/python.pid" ]; then
    PYTHON_PID=$(cat "$PROJECT_DIR/logs/python.pid")
    if kill -0 $PYTHON_PID 2>/dev/null; then
        echo "Stopping Python service (PID: $PYTHON_PID)..."
        kill $PYTHON_PID
        sleep 2
        if kill -0 $PYTHON_PID 2>/dev/null; then
            echo "Force killing Python service..."
            kill -9 $PYTHON_PID
        fi
        echo "Python service stopped."
    else
        echo "Python service not running."
    fi
    rm -f "$PROJECT_DIR/logs/python.pid"
else
    echo "Python PID file not found."
fi

PIDS=$(pgrep -f "track-analysis-go\|python.*main.py" 2>/dev/null)
if [ -n "$PIDS" ]; then
    echo "Found additional processes, killing..."
    echo "$PIDS" | xargs kill 2>/dev/null
    sleep 1
    echo "$PIDS" | xargs kill -9 2>/dev/null
fi

echo "=========================================="
echo "All services stopped."
echo "=========================================="
