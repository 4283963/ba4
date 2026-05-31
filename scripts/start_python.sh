#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR/python-analyzer"

export PYTHON_PORT=8081
export UPLOAD_DIR="$PROJECT_DIR/shared/uploads"
export RESULT_DIR="$PROJECT_DIR/shared/results"
export GO_CALLBACK_URL="http://localhost:8080/api/task/callback"
export SAMPLE_INTERVAL_MM=25
export BUMP_WINDOW_SIZE=100
export BUMP_THRESHOLD_STD=3.0
export MAX_BUMP_POINTS=50
export CHUNK_SIZE=1000000

echo "=========================================="
echo "Starting Python Waveform Analysis Service"
echo "=========================================="
echo "Port: $PYTHON_PORT"
echo "Upload dir: $UPLOAD_DIR"
echo "Result dir: $RESULT_DIR"
echo "Go callback URL: $GO_CALLBACK_URL"
echo "Sample interval: $SAMPLE_INTERVAL_MM mm"
echo "=========================================="

if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

echo "Activating virtual environment..."
source venv/bin/activate

echo "Installing Python dependencies..."
pip install -r requirements.txt

echo "Starting Python service..."
python main.py
