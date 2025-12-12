# Backend Dockerfile for FastAPI with uv
FROM python:3.11-slim AS base

# Install system dependencies including supervisord
RUN apt-get update && apt-get install -y \
    curl \
    build-essential \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies
RUN uv sync --frozen --no-dev

# Copy application code
COPY . .

# Copy supervisord configuration
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Create media directory
RUN mkdir -p /app/media

# Expose port
EXPOSE 8000

# Use supervisord to manage both uvicorn and celery processes
CMD ["supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]

