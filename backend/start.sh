#!/bin/sh
set -e

# Use PORT environment variable if set, otherwise default to 8000
PORT=${PORT:-8000}

# Check if we should run both app and worker (for single-machine deployments)
# Set RUN_BOTH=true to run both processes on the same machine
if [ "${RUN_BOTH:-false}" = "true" ]; then
    # Run both uvicorn and celery worker in the same container
    # This ensures they share the same volume
    echo "Starting both app and worker processes on the same machine..."
    
    # Start uvicorn in background
    uv run uvicorn app.main:app --host 0.0.0.0 --port "$PORT" &
    UVICORN_PID=$!
    echo "Started uvicorn (PID: $UVICORN_PID)"
    
    # Start celery worker in background
    uv run python -m celery -A celery_app worker -l info &
    CELERY_PID=$!
    echo "Started celery worker (PID: $CELERY_PID)"
    
    # Function to cleanup on exit
    cleanup() {
        echo "Shutting down processes..."
        kill $UVICORN_PID $CELERY_PID 2>/dev/null || true
        wait $UVICORN_PID $CELERY_PID 2>/dev/null || true
    }
    
    # Trap signals to cleanup
    trap cleanup TERM INT
    
    # Wait for both processes
    # If one exits, we wait for the other, then exit
    # Fly.io will restart the container if the exit code is non-zero
    wait $UVICORN_PID
    UVICORN_EXIT=$?
    
    wait $CELERY_PID  
    CELERY_EXIT=$?
    
    # Exit with non-zero if either process failed
    if [ $UVICORN_EXIT -ne 0 ] || [ $CELERY_EXIT -ne 0 ]; then
        exit 1
    fi
    exit 0
else
    # Start uvicorn only (default behavior)
    exec uv run uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
fi

