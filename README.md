# PDF Form Filler

An intelligent PDF form filling application that uses AI to analyze and automatically populate PDF forms.

## Setup Instructions

### Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB 6+ (database)
- Redis 7+ (for Celery)
- uv (Python package manager)
- pnpm (Node.js package manager)

**Note:** The application uses MongoDB as the database (migrated from Django/SQLite). It uses PyMongo Async API (Motor is deprecated as of May 14, 2025).

### 1. System Dependencies

**MongoDB Setup:**
```bash
# Install MongoDB (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install -y mongodb

# Start MongoDB service
sudo systemctl start mongodb
sudo systemctl enable mongodb

# Verify MongoDB is running
mongosh --eval "db.version()"
```

**Redis Setup:**
```bash
# Install Redis (Ubuntu/Debian)
sudo apt-get install -y redis-server

# Start Redis service
sudo systemctl start redis-server
sudo systemctl enable redis-server

# Verify Redis is running
redis-cli ping
```

**Note:** The application uses text-based form field extraction and analysis, so no image conversion libraries (like poppler-utils) are required.

### 2. Database Setup

**MongoDB** - No migrations needed! MongoDB is schema-less, so the database and collections will be created automatically when you first run the application.

The application will create:
- Database: `ai_document_services` (configurable via `DATABASE_NAME`)
- Collections (organized by feature):
  - **PDF Form Filler**: `pdf_form_documents`, `pdf_form_jobs`
  - **RAG**: `rag_knowledge_bases`, `rag_documents`, `rag_document_chunks`, `rag_chat_sessions`, `rag_chat_messages`
  - **Document Evaluator**: `eval_documents`, `eval_evaluations`, `eval_results`, `eval_chunks`

**Collection Naming Convention**: All collections are prefixed with their feature name (`pdf_form_*`, `rag_*`, `eval_*`) for better organization and namespace separation.

Indexes are automatically created by Beanie based on model definitions.

### 3. Backend Setup

```bash
cd backend

# Install dependencies using uv
uv sync

# Create .env file (copy from .env.example if available)
# Update the following variables:
# - MONGODB_URL (default: mongodb://localhost:27017)
# - DATABASE_NAME (default: ai_document_services)
# - OPENAI_API_KEY (required - update with your actual key)
# - SECRET_KEY (for production, use a secure random key)

# Example .env file (copy from .env.example):
# cp .env.example .env
# Then edit .env and update the API keys

# Or create manually:
cat > .env << 'EOF'
SECRET_KEY=your-secret-key-here
DEBUG=True
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=ai_document_services
OPENAI_API_KEY=your-openai-api-key-here
OPENAI_MODEL=gpt-5-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_EMBEDDING_DIM=1024
PINECONE_API_KEY=your-pinecone-api-key-here
PINECONE_ENVIRONMENT=us-east1-gcp
PINECONE_INDEX_NAME_RAG=pr-test-rag
PINECONE_INDEX_NAME_DOC_EVALUATOR=pr-test-doc-evaluator
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
EOF
```

### 4. Frontend Setup

```bash
cd frontend

# Install dependencies
pnpm install

# Create .env.local file (copy from .env.local.example if available)
# Or create manually with: NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 5. Running the Application

You'll need **3 terminal windows**:

**Terminal 1 - FastAPI Backend:**
```bash
cd backend
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# Running at http://localhost:8000
# API docs available at http://localhost:8000/docs
```

**Terminal 2 - Celery Worker:**
```bash
cd backend
uv run python -m celery -A celery_app worker -l info
```

**Terminal 3 - Next.js Frontend:**
```bash
cd frontend
pnpm run dev
# Running at http://localhost:3000
```

### 6. Environment Variables

**Backend (.env):**
- `SECRET_KEY` - Secret key for application (use a secure random key in production)
- `DEBUG=True` - Debug mode (set to False in production)
- `MONGODB_URL=mongodb://localhost:27017` - MongoDB connection string
- `DATABASE_NAME=ai_document_services` - MongoDB database name
- `OPENAI_API_KEY=your-openai-api-key-here` - **Required - Update with your OpenAI API key**
- `OPENAI_MODEL=gpt-5-mini` - OpenAI model to use (default: gpt-5-mini)
- `OPENAI_EMBEDDING_MODEL=text-embedding-3-small` - OpenAI embedding model for RAG (default: text-embedding-3-small)
- `OPENAI_EMBEDDING_DIM=1024` - Embedding dimensions (default: 1024)
- `PINECONE_API_KEY=your-pinecone-api-key-here` - **Required for RAG and Document Evaluator features - Update with your Pinecone API key**
- `PINECONE_ENVIRONMENT=us-east1-gcp` - Pinecone environment/region (default: us-east1-gcp)
- `PINECONE_INDEX_NAME_RAG=pr-test-rag` - Pinecone index name for RAG feature (default: rag-assistant-2025)
- `PINECONE_INDEX_NAME_DOC_EVALUATOR=pr-test-doc-evaluator` - Pinecone index name for Document Evaluator feature
- `CELERY_BROKER_URL=redis://localhost:6379/0` - Redis broker URL for Celery
- `CELERY_RESULT_BACKEND=redis://localhost:6379/0` - Redis result backend URL
- `CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000` - Comma-separated list of allowed CORS origins

**Frontend (.env.local):**
- `NEXT_PUBLIC_API_URL=http://localhost:8000` - Backend API URL (must be prefixed with `NEXT_PUBLIC_` to be accessible in browser)

## Project Structure

```
.
├── backend/                 # FastAPI backend
│   ├── app/                 # FastAPI application
│   │   ├── main.py          # FastAPI app entry point
│   │   ├── config.py        # Application settings (Pydantic)
│   │   ├── database.py      # MongoDB connection & Beanie init
│   │   ├── models.py        # Beanie document models
│   │   ├── schemas.py       # Pydantic request/response schemas
│   │   ├── api/             # API routes
│   │   │   └── v1/          # API version 1
│   │   │       ├── documents.py
│   │   │       └── jobs.py
│   │   ├── services/        # Business logic services
│   │   │   ├── pdf_extractor.py
│   │   │   ├── ai_analyzer.py
│   │   │   └── pdf_filler.py
│   │   └── tasks/           # Celery tasks
│   │       └── pdf_processing.py
│   ├── celery_app.py        # Celery configuration
│   └── media/               # Uploaded files
├── frontend/                # Next.js 16 frontend
│   ├── app/                 # App Router (Next.js routing)
│   │   ├── layout.jsx       # Root layout
│   │   ├── page.jsx          # Home page
│   │   ├── pdf-form-filler/   # Route pages
│   │   │   └── page.jsx
│   │   └── globals.css       # Global styles
│   ├── components/          # React components
│   ├── hooks/               # Custom React hooks
│   ├── services/            # API service layer
│   ├── public/              # Static assets
│   ├── next.config.js       # Next.js configuration
│   └── package.json
└── PRD.md                   # Project requirements document
```

## Usage

1. Upload a PDF form via the web interface
2. Select the page to process
3. Optionally provide context about what to fill
4. Click "Process Form"
5. Wait for AI analysis and form filling
6. Download the filled PDF

## API Endpoints

- `POST /api/v1/documents/` - Upload PDF document
- `GET /api/v1/documents/` - List documents (with pagination: `?skip=0&limit=100`)
- `GET /api/v1/documents/{id}` - Get document details
- `GET /api/v1/documents/{id}/file/` - Serve PDF file (with range request support)
- `DELETE /api/v1/documents/{id}` - Delete document
- `POST /api/v1/jobs/` - Create processing job
- `GET /api/v1/jobs/` - List jobs (with pagination: `?skip=0&limit=100`)
- `GET /api/v1/jobs/{id}` - Get job status
- `GET /api/v1/jobs/{id}/download` - Download filled PDF

**API Documentation:**
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Migration from Django

This project has been migrated from Django to FastAPI with MongoDB. Key changes:

- **Database**: SQLite/PostgreSQL → MongoDB (using Beanie ODM)
- **Framework**: Django REST Framework → FastAPI
- **ORM**: Django ORM → Beanie (built on Pydantic and Motor)
- **Settings**: Django settings.py → Pydantic Settings
- **Serializers**: Django serializers → Pydantic schemas
- **Migrations**: Django migrations → No migrations (MongoDB is schema-less)

All existing functionality has been preserved, including:
- PDF upload and management
- AI-powered form field analysis
- Async PDF processing with Celery
- File serving with range request support

## Troubleshooting

- **MongoDB Connection Issues:**
  - Ensure MongoDB is running: `sudo systemctl status mongodb`
  - Check connection string in `.env`: `MONGODB_URL`
  - Verify database name: `DATABASE_NAME`

- **Redis/Celery Issues:**
  - Ensure Redis is running: `redis-cli ping`
  - Check Celery broker URL in `.env`
  - Verify Celery worker is running and connected

- **API Issues:**
  - Check that OpenAI API key is set correctly in `.env`
  - Verify CORS settings if frontend can't connect
  - Check FastAPI logs for errors
  - Check Celery worker logs for processing errors

- **PDF Processing Issues:**
  - If form fields are not detected: Ensure the PDF contains interactive form fields (not just text/images)
  - Check Celery worker logs for detailed error messages
  - Verify file paths are correct and files exist

- **General:**
  - Check application logs for detailed error messages
  - Verify all environment variables are set correctly
  - Ensure all services (MongoDB, Redis) are running

## Production Deployment

**Important considerations for production:**

1. **Security:**
   - Set `DEBUG=False` in production
   - Use a secure `SECRET_KEY` (generate with: `openssl rand -hex 32`)
   - Configure proper CORS origins (don't use `*`)

2. **MongoDB:**
   - Use MongoDB Atlas or a managed MongoDB service
   - Configure authentication and connection security
   - Set up proper indexes (already defined in models)
   - Enable MongoDB backups

3. **Performance:**
   - Use a production ASGI server (e.g., Gunicorn with Uvicorn workers)
   - Configure proper connection pooling for MongoDB
   - Set up Redis persistence for Celery
   - Use a reverse proxy (Nginx) for static files

4. **Monitoring:**
   - Set up application monitoring (e.g., Sentry)
   - Monitor MongoDB performance
   - Monitor Celery task queue
   - Set up logging aggregation

## Development

**Running Tests:**
```bash
cd backend
uv run pytest
```

**Code Formatting:**
```bash
cd backend
uv run black app/
uv run isort app/
```

**Type Checking:**
```bash
cd backend
uv run mypy app/
```
