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

**Important**: The volume is mounted at `/app/media` and `MEDIA_ROOT` is set to `/app/media` in `fly.toml`. 
If you scale to multiple machines, each machine has its own volume instance, so files uploaded on one machine 
won't be accessible from another. For production, consider using a shared storage solution (S3, etc.) or 
ensure all processes run on the same machine.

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

### 7. Process Configuration (Using Supervisord)

**Solution**: The application uses **supervisord** (recommended by Fly.io) to run both the FastAPI server and Celery worker on the same machine. This ensures they share the same volume and can access the same files.

**How it works:**
- **Supervisord** is a process manager that runs both processes in the same container
- Both `uvicorn` (FastAPI) and `celery` worker run concurrently on the same machine
- They share the `/app/media` volume, so files uploaded by FastAPI are accessible to Celery
- Supervisord provides automatic restarts and centralized logging

**Configuration files:**
- `supervisord.conf` - Defines both processes
- `Dockerfile` - Installs supervisord and copies config
- `fly.toml` - Uses supervisord as the entry point

**To verify it's working:**

```bash
# Check that only app process machines exist (not separate worker machines)
fly machines list --app ps-test-backend

# Check logs to see both processes running
fly logs --app ps-test-backend --process app
# You should see logs from both uvicorn and celery worker
```

**If you need separate machines later (for scaling with shared storage):**

1. Update `fly.toml` to define separate processes:
   ```toml
   [processes]
     app = "uv run uvicorn app.main:app --host 0.0.0.0 --port 8000"
     worker = "uv run python -m celery -A celery_app worker -l info"
   ```

2. Implement shared storage (S3/R2) for file access between machines

3. Update code to upload/download files from shared storage instead of local filesystem

4. Scale separately: `fly scale count app=1 worker=1 --app ps-test-backend`

**Reference**: [Fly.io Multiple Processes Guide](https://fly.io/docs/app-guides/multiple-processes/)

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

## Understanding Fly.io Machines

### Stopped Machines (Standby)

When you deploy, you may see extra machines that are **stopped**. These are **standby machines** created by Fly.io for high availability:

- **Purpose**: Automatically start if the primary machine fails (failover)
- **Resource Usage**: They don't consume CPU/memory when stopped (only storage)
- **Cost**: Minimal - you only pay for the storage, not compute resources
- **Action Needed**: **No action required** - this is normal Fly.io behavior

**Example output:**
```
MACHINE ID    STATE    ROLE    PROCESS    REGION
abc123        started  primary app        sin
def456        stopped  standby app        sin
ghi789        started  primary worker     sin
jkl012        stopped  standby worker     sin
```

### Check Machine Status

```bash
# List all machines for an app
fly machines list --app ps-test-backend

# List only running machines
fly machines list --app ps-test-backend --state started

# List only stopped machines
fly machines list --app ps-test-backend --state stopped
```

### Remove Standby Machines (Optional)

If you want to remove standby machines to reduce storage costs:

```bash
# List machines to see IDs
fly machines list --app ps-test-backend

# Remove a specific stopped machine (replace MACHINE_ID)
fly machines destroy MACHINE_ID --app ps-test-backend --force
```

**Note**: Removing standby machines reduces high availability. Fly.io may recreate them on the next deploy.

## Troubleshooting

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
- `MEDIA_ROOT` is set to `/app/media` in `fly.toml` to ensure correct path resolution
- **Important**: If you scale to multiple machines, each machine has its own volume instance. Files uploaded on one machine won't be accessible from workers on another machine. Consider using shared storage (S3, etc.) for multi-machine deployments.
- Both apps use auto-scaling (min_machines_running = 0) to save costs
- CORS is configured to allow requests from the frontend app
- The Celery worker runs as a separate process in the backend app
- Environment variables are set as secrets for security

