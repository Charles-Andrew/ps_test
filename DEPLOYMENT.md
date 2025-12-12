# Fly.io Deployment Guide

This guide walks you through deploying the AI Document Services application to Fly.io with separate frontend and backend apps.

## Architecture

- **Frontend App**: Next.js application (512MB RAM)
- **Backend App**: FastAPI + Celery worker (1GB RAM, multiple processes)
- **External Services**: MongoDB Atlas, Upstash Redis

## Prerequisites

1. Install Fly CLI: https://fly.io/docs/hands-on/install-flyctl/
2. Create a Fly.io account: https://fly.io/
3. Authenticate: `fly auth login`
4. Have MongoDB Atlas connection string ready
5. Have OpenAI and Pinecone API keys ready

## Initial Setup

### 1. Create Redis Instance

```bash
fly redis create
# Note the Redis URL that will be displayed
```

## Frontend Deployment

### 1. Navigate to Frontend Directory

```bash
cd frontend
```

### 2. Initialize Fly App (if not already done)

```bash
fly launch --no-deploy --name ps-test-frontend
```

### 3. Set Memory to 512MB

```bash
fly scale vm shared-cpu-1x --memory 512 --app ps-test-frontend
```

### 4. Set Environment Variable

```bash
# Replace with your actual backend URL after backend is deployed
fly secrets set NEXT_PUBLIC_API_URL=https://ps-test-backend.fly.dev --app ps-test-frontend
```

### 5. Deploy

```bash
fly deploy --app ps-test-frontend
```

## Backend Deployment

### 1. Navigate to Backend Directory

```bash
cd backend
```

### 2. Initialize Fly App (if not already done)

```bash
fly launch --no-deploy --name ps-test-backend
```

### 3. Set Memory to 1GB

```bash
fly scale vm shared-cpu-1x --memory 1024 --app ps-test-backend
```

### 4. Create Persistent Volume for Media Files

```bash
# Using Singapore region (sin) as configured in fly.toml
fly volumes create media_data --size 10 --region sin --app ps-test-backend
```

### 5. Set Secrets

```bash
# Generate a secure secret key (you can use: openssl rand -hex 32)
fly secrets set SECRET_KEY=<your-secret-key> --app ps-test-backend

# MongoDB Atlas connection string
fly secrets set MONGODB_URL=<mongodb-atlas-connection-string> --app ps-test-backend

# API Keys
fly secrets set OPENAI_API_KEY=<your-openai-key> --app ps-test-backend
fly secrets set PINECONE_API_KEY=<your-pinecone-key> --app ps-test-backend

# Redis connection (from step 1)
fly secrets set CELERY_BROKER_URL=<redis-url-from-upstash> --app ps-test-backend
fly secrets set CELERY_RESULT_BACKEND=<redis-url-from-upstash> --app ps-test-backend

# CORS - replace with your frontend URL
fly secrets set CORS_ORIGINS=https://ps-test-frontend.fly.dev --app ps-test-backend

# Production settings
fly secrets set DEBUG=False --app ps-test-backend
```

### 6. Deploy

```bash
fly deploy --app ps-test-backend
```

### 7. Scale Worker (Optional)

```bash
# Scale worker process if needed
fly scale count worker=2 --app ps-test-backend
```

## Update Frontend API URL

After backend is deployed, update the frontend's API URL:

```bash
cd frontend
fly secrets set NEXT_PUBLIC_API_URL=https://ps-test-backend.fly.dev --app ps-test-frontend
fly deploy --app ps-test-frontend
```

## Verification

### Check App Status

```bash
# Frontend
fly status --app ps-test-frontend

# Backend
fly status --app ps-test-backend
```

### View Logs

```bash
# Frontend logs
fly logs --app ps-test-frontend

# Backend logs (all processes)
fly logs --app ps-test-backend

# Backend app process only
fly logs --app ps-test-backend --process app

# Backend worker process only
fly logs --app ps-test-backend --process worker
```

### Test Endpoints

- Frontend: `https://ps-test-frontend.fly.dev`
- Backend API: `https://ps-test-backend.fly.dev/api/v1/...`
- Backend Health: `https://ps-test-backend.fly.dev/health`
- Backend Docs: `https://ps-test-backend.fly.dev/docs`

## Scaling

### Scale Frontend

```bash
fly scale count app=2 --app ps-test-frontend
```

### Scale Backend

```bash
# Scale app process
fly scale count app=2 --app ps-test-backend

# Scale worker process
fly scale count worker=2 --app ps-test-backend
```

## Troubleshooting

### Check Machine Status

```bash
fly machines list --app ps-test-backend
```

### SSH into Machine

```bash
fly ssh console --app ps-test-backend
```

### View Environment Variables

```bash
fly secrets list --app ps-test-backend
```

### Restart App

```bash
fly apps restart ps-test-backend
```

## File Structure

```
.
├── frontend/
│   ├── Dockerfile
│   ├── fly.toml
│   └── .dockerignore
├── backend/
│   ├── Dockerfile
│   ├── fly.toml
│   └── .dockerignore
└── DEPLOYMENT.md (this file)
```

## Notes

- The backend uses a persistent volume for media files at `/app/media`
- Both apps use auto-scaling (min_machines_running = 0) to save costs
- CORS is configured to allow requests from the frontend app
- The Celery worker runs as a separate process in the backend app
- Environment variables are set as secrets for security

