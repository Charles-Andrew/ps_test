# PDF Form Filler

An intelligent PDF form filling application that uses AI to analyze and automatically populate PDF forms.

## Setup Instructions

### Prerequisites

- Python 3.11+
- Node.js 18+
- Redis 7+ (for Celery)
- uv (Python package manager)
- pnpm (Node.js package manager)

**Note:** Currently using SQLite for development. PostgreSQL should be used in production (see TODO).

### 1. System Dependencies

Run the system setup script (if available):
```bash
bash setup-system.sh
```

**Note:** The application uses text-based form field extraction and analysis, so no image conversion libraries (like poppler-utils) are required.

### 2. Database Setup

**Currently using SQLite** - No setup needed! The database file (`db.sqlite3`) will be created automatically when you run migrations.

**For Production:** Switch to PostgreSQL (see TODO). If you want to use PostgreSQL now, uncomment the PostgreSQL configuration in `backend/config/settings.py` and run:

```bash
bash setup-database.sh
```

### 3. Backend Setup

```bash
cd backend

# Dependencies are already installed via uv
# Create .env file (copy from .env.example and update values)
# Update OPENAI_API_KEY with your actual key

# Run migrations (creates db.sqlite3 automatically)
uv run python manage.py makemigrations
uv run python manage.py migrate

# Create superuser (optional)
uv run python manage.py createsuperuser
```

**Note:** SQLite database file will be created at `backend/db.sqlite3` automatically.

### 4. Frontend Setup

```bash
cd frontend

# Dependencies are already installed via pnpm
# .env file is already created with API URL
```

### 5. Running the Application

You'll need **3 terminal windows**:

**Terminal 1 - Django Backend:**
```bash
cd backend
uv run python manage.py runserver
# Running at http://localhost:8000
```

**Terminal 2 - Celery Worker:**
```bash
cd backend
uv run python -m celery -A config worker -l info
```

**Terminal 3 - React Frontend:**
```bash
cd frontend
pnpm run dev
# Running at http://localhost:5173
```

### 6. Environment Variables

**Backend (.env):**
- `DJANGO_SECRET_KEY` - Django secret key
- `DEBUG=True` - Debug mode
- `DB_NAME=pdf_form_filler` - Database name
- `DB_USER=pdfuser` - Database user
- `DB_PASSWORD=your_secure_password` - Database password
- `OPENAI_API_KEY=your-openai-api-key-here` - **Update this with your OpenAI API key**
- `OPENAI_MODEL=gpt-5-mini` - OpenAI model to use (default: gpt-5-mini)

**Frontend (.env):**
- `VITE_API_URL=http://localhost:8000` - Backend API URL

## Project Structure

```
.
├── backend/                 # Django backend
│   ├── config/              # Django project settings
│   ├── apps/
│   │   └── ai_doc_filler/   # Main app
│   │       ├── models.py
│   │       ├── views.py
│   │       ├── serializers.py
│   │       ├── tasks.py
│   │       └── services/    # PDF processing services
│   └── media/               # Uploaded files
├── frontend/                # React frontend
│   ├── src/
│   │   ├── components/      # React components
│   │   ├── services/        # API service layer
│   │   └── hooks/           # Custom hooks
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

- `POST /api/documents/` - Upload PDF document
- `GET /api/documents/` - List documents
- `POST /api/jobs/` - Create processing job
- `GET /api/jobs/{id}/` - Get job status
- `GET /api/jobs/{id}/download/` - Download filled PDF

## Troubleshooting

- Ensure Redis is running (for Celery)
- Check that OpenAI API key is set correctly
- Verify CORS settings if frontend can't connect
- Check Celery worker logs for processing errors
- SQLite database is created automatically - no database server needed for development
- If form fields are not detected: Ensure the PDF contains interactive form fields (not just text/images)

## Production Notes

**TODO:** Switch to PostgreSQL for production deployment. Update `backend/config/settings.py` to use PostgreSQL configuration instead of SQLite.

