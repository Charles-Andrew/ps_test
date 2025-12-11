# AI Document Services

An intelligent document processing platform with three main features:
- **PDF Form Filler**: AI-powered automatic PDF form filling
- **RAG Assistant**: Document-based question answering with vector search
- **Document Evaluator**: AI-powered document evaluation and scoring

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
PINECONE_INDEX_NAME_RAG=rag-assistant-2025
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
- `PINECONE_INDEX_NAME_RAG=rag-assistant-2025` - Pinecone index name for RAG feature (default: rag-assistant-2025)
- `DSPY_OPTIMIZED_PROGRAM_PATH` - Optional path to DSPy optimized program (for advanced RAG features)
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
│   │   │       ├── documents.py          # PDF Form Filler: document upload
│   │   │       ├── jobs.py               # PDF Form Filler: processing jobs
│   │   │       ├── knowledge_bases.py    # RAG: knowledge base management
│   │   │       ├── rag_documents.py      # RAG: document upload & chunking
│   │   │       ├── chat.py               # RAG: chat sessions & messages
│   │   │       ├── evaluation_documents.py  # Document Evaluator: document upload
│   │   │       └── document_evaluations.py   # Document Evaluator: evaluation jobs
│   │   ├── services/        # Business logic services
│   │   │   ├── pdf_extractor.py      # PDF Form Filler: field extraction
│   │   │   ├── ai_analyzer.py        # PDF Form Filler: AI analysis
│   │   │   ├── pdf_filler.py         # PDF Form Filler: form filling
│   │   │   ├── rag_service.py        # RAG: query processing
│   │   │   ├── embedding_service.py  # RAG: text embeddings
│   │   │   ├── chunking_service.py   # RAG: document chunking
│   │   │   ├── pinecone_service.py   # RAG & Evaluator: vector DB operations
│   │   │   ├── document_evaluator.py  # Document Evaluator: evaluation logic
│   │   │   └── criteria_extractor.py  # Document Evaluator: criteria extraction
│   │   └── tasks/           # Celery tasks
│   │       ├── pdf_processing.py         # PDF Form Filler: async processing
│   │       └── document_evaluation.py    # Document Evaluator: async processing
│   ├── celery_app.py        # Celery configuration
│   └── media/               # Uploaded files
├── frontend/                # Next.js 16 frontend
│   ├── app/                 # App Router (Next.js routing)
│   │   ├── layout.jsx       # Root layout
│   │   ├── page.jsx         # Home page
│   │   ├── pdf-form-filler/ # PDF Form Filler route
│   │   │   └── page.jsx
│   │   ├── rag/             # RAG Assistant route
│   │   │   └── page.jsx
│   │   ├── document-evaluator/  # Document Evaluator route
│   │   │   └── page.jsx
│   │   └── globals.css      # Global styles
│   ├── components/          # React components
│   ├── hooks/               # Custom React hooks
│   ├── services/            # API service layer
│   ├── public/              # Static assets
│   ├── next.config.js       # Next.js configuration
│   └── package.json
└── PRDs/                    # Project requirements documents
    └── RAG - PRD.md         # RAG feature PRD
```

## Usage

### PDF Form Filler
1. Navigate to `/pdf-form-filler`
2. Upload a PDF form via the web interface
3. Select the page to process
4. Optionally provide context about what to fill
5. Click "Process Form"
6. Wait for AI analysis and form filling
7. Download the filled PDF

### RAG Assistant
1. Navigate to `/rag`
2. Create a knowledge base
3. Upload documents to the knowledge base
4. Wait for document processing and chunking
5. Create a chat session
6. Ask questions about your documents
7. View citations and sources

### Document Evaluator
1. Navigate to `/document-evaluator`
2. Upload Document A (requirements/criteria) and Document B (service offerings)
3. Create an evaluation
4. Wait for AI analysis and scoring
5. View detailed evaluation results with scores and explanations

## API Endpoints

### PDF Form Filler
- `POST /api/v1/documents/` - Upload PDF document
- `GET /api/v1/documents/` - List documents (with pagination: `?skip=0&limit=100`)
- `GET /api/v1/documents/{id}` - Get document details
- `GET /api/v1/documents/{id}/file/` - Serve PDF file (with range request support)
- `DELETE /api/v1/documents/{id}` - Delete document
- `POST /api/v1/jobs/` - Create processing job
- `GET /api/v1/jobs/` - List jobs (with pagination: `?skip=0&limit=100`)
- `GET /api/v1/jobs/{id}` - Get job status with document details
- `PATCH /api/v1/jobs/{id}` - Update job (e.g., retry failed job)
- `GET /api/v1/jobs/{id}/file/` - Serve processed PDF file (with range request support)
- `GET /api/v1/jobs/{id}/download` - Download filled PDF
- `DELETE /api/v1/jobs/{id}` - Delete job

### RAG Assistant
- `POST /api/v1/knowledge-bases/` - Create knowledge base
- `GET /api/v1/knowledge-bases/` - List knowledge bases
- `GET /api/v1/knowledge-bases/{kb_id}` - Get knowledge base details
- `PUT /api/v1/knowledge-bases/{kb_id}` - Update knowledge base
- `DELETE /api/v1/knowledge-bases/{kb_id}` - Delete knowledge base
- `POST /api/v1/rag-documents/` - Upload document to knowledge base
- `GET /api/v1/rag-documents/` - List documents in knowledge base
- `GET /api/v1/rag-documents/{doc_id}` - Get document details
- `DELETE /api/v1/rag-documents/{doc_id}` - Delete document
- `POST /api/v1/chat/sessions/` - Create chat session
- `GET /api/v1/chat/sessions/` - List chat sessions
- `GET /api/v1/chat/sessions/{session_id}` - Get chat session with messages
- `POST /api/v1/chat/sessions/{session_id}/messages` - Send message and get response
- `DELETE /api/v1/chat/sessions/{session_id}` - Delete chat session

### Document Evaluator
- `POST /api/v1/evaluation-documents/` - Upload evaluation document (with optional document_type: a or b)
- `GET /api/v1/evaluation-documents/` - List evaluation documents
- `GET /api/v1/evaluation-documents/{document_id}` - Get document details
- `GET /api/v1/evaluation-documents/{document_id}/file/` - Serve PDF file
- `DELETE /api/v1/evaluation-documents/{document_id}` - Delete document
- `GET /api/v1/document-evaluations/active` - Get active evaluation (or create if none)
- `POST /api/v1/document-evaluations/` - Create evaluation
- `GET /api/v1/document-evaluations/` - List evaluations
- `GET /api/v1/document-evaluations/{evaluation_id}` - Get evaluation details
- `GET /api/v1/document-evaluations/{evaluation_id}/criteria` - Get extracted criteria
- `POST /api/v1/document-evaluations/{evaluation_id}/retry` - Retry failed evaluation
- `POST /api/v1/document-evaluations/{evaluation_id}/reanalyze` - Reanalyze evaluation
- `DELETE /api/v1/document-evaluations/{evaluation_id}` - Delete evaluation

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

All existing functionality has been preserved and extended, including:
- PDF upload and management
- AI-powered form field analysis
- Async PDF processing with Celery
- File serving with range request support
- RAG document processing and chat
- Document evaluation and scoring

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

- **RAG/Document Evaluator Issues:**
  - Ensure Pinecone API key is set correctly in `.env`
  - Verify Pinecone index names match your Pinecone account
  - Check that Pinecone indexes exist and are accessible
  - Verify embedding model settings match your Pinecone index dimensions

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
