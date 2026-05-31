#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR/go-service"

export SERVER_PORT=8080
export UPLOAD_DIR="$PROJECT_DIR/shared/uploads"
export RESULT_DIR="$PROJECT_DIR/shared/results"
export PYTHON_NOTIFY_URL="http://localhost:8081/task"
export GO_CALLBACK_URL="http://localhost:8080/api/task/callback"

echo "=========================================="
echo "Starting Go Task Distribution Service"
echo "=========================================="
echo "Port: $SERVER_PORT"
echo "Upload dir: $UPLOAD_DIR"
echo "Result dir: $RESULT_DIR"
echo "Python notify URL: $PYTHON_NOTIFY_URL"
echo "=========================================="

if [ ! -f "go.mod" ]; then
    echo "Initializing Go module..."
    go mod init track-analysis 2>/dev/null || true
fi

echo "Downloading Go dependencies..."
go mod download

echo "Building Go service..."
go build -o track-analysis-go .

if [ $? -eq 0 ]; then
    echo "Build successful! Starting server..."
    ./track-analysis-go
else
    echo "Build failed. Running with go run instead..."
    go run main.go
fi
