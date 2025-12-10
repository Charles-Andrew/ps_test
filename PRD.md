# PRD.md - AI PDF Form Filler Project

## Project Overview

An intelligent PDF form filling application that uses AI to analyze and automatically populate PDF forms. The system takes a PDF document, allows users to specify which page to process, uses AI to analyze the content and form fields, and exports a completed PDF with accurate field population.

## Tech Stack

### Frontend
- **Next.js 16.0.7** - React framework with App Router
- **React 19.2** - Modern UI framework
- **Axios** - HTTP client for API communication
- **React Dropzone** - File upload handling
- **TailwindCSS 4.1** - Styling framework
- **React-PDF** - PDF preview and page selection
- **pnpm** - Fast, disk space efficient package manager

### Backend
- **Django 5.x** - Python web framework
- **Django REST Framework** - API development
- **Celery** - Asynchronous task processing
- **Redis** - Message broker for Celery
- **pypdf** (latest) - PDF manipulation and form field extraction
- **OpenAI API (GPT-4o)** - AI-powered document analysis
- **uv** - Fast Python package installer and project manager

### Database & Infrastructure
- **PostgreSQL 16** - Primary database (local)
- **Redis** - Task queue and caching (local)

## Architecture

### System Flow
```
1. User uploads PDF → Frontend
2. PDF sent to Backend API → Django
3. PDF stored locally → Media Storage
4. Extract form fields → pypdf
5. Analyze specified page → OpenAI GPT-4o Vision
6. Generate field values → AI Processing
7. Fill PDF form → pypdf
8. Return completed PDF → User
```

### Component Architecture

```
┌─────────────────────────────────────────────────┐
│           Next.js 16 Frontend                  │
│  - Upload Interface                             │
│  - PDF Preview                                  │
│  - Page Selection                               │
│  - Field Mapping UI                             │
│  - App Router (file-based routing)             │
└─────────────────┬───────────────────────────────┘
                  │ REST API
┌─────────────────▼───────────────────────────────┐
│           Django Backend                        │
│  ┌──────────────────────────────────────────┐  │
│  │  API Layer (DRF)                         │  │
│  │  - Upload Endpoint                        │  │
│  │  - Processing Status                      │  │
│  │  - Download Endpoint                      │  │
│  └──────────────┬───────────────────────────┘  │
│                 │                               │
│  ┌──────────────▼───────────────────────────┐  │
│  │  PDF Processing Service                   │  │
│  │  - Form Field Extraction (pypdf)         │  │
│  │  - Page Image Rendering                   │  │
│  │  - Field Position Analysis                │  │
│  └──────────────┬───────────────────────────┘  │
│                 │                               │
│  ┌──────────────▼───────────────────────────┐  │
│  │  AI Analysis Service                      │  │
│  │  - OpenAI API Integration                 │  │
│  │  - GPT-4o Vision Analysis                 │  │
│  │  - Field Value Generation                 │  │
│  └──────────────┬───────────────────────────┘  │
│                 │                               │
│  ┌──────────────▼───────────────────────────┐  │
│  │  Form Filling Service                     │  │
│  │  - Field Mapping                          │  │
│  │  - Value Assignment                       │  │
│  │  - PDF Export                             │  │
│  └──────────────────────────────────────────┘  │
└─────────────────┬───────────────────────────────┘
                  │
┌─────────────────▼───────────────────────────────┐
│         PostgreSQL Database                     │
│  - Document metadata                            │
│  - Processing history                           │
│  - Field mappings                               │
│  - User sessions                                │
└─────────────────────────────────────────────────┘
```

## PDF Manipulation Strategy

### Recommended Approach

After analyzing current best practices for PDF form manipulation in Python, here's the optimal approach:

#### **pypdf** (Primary Library)
```python
from pypdf import PdfReader, PdfWriter

# Extract form fields
reader = PdfReader("form.pdf")
fields = reader.get_fields()

# Fill form
writer = PdfWriter()
writer.append(reader)
writer.update_page_form_field_values(
    writer.pages[page_number],
    {"field_name": "value"},
    auto_regenerate=False
)
```

**Why pypdf?**
- Modern, actively maintained (latest version)
- Excellent form field support
- Clean API for field extraction and modification
- Handles text fields, checkboxes, radio buttons
- Proper page-specific field handling
- No external dependencies

### Form Field Extraction Process

```python
# services/pdf_extractor.py

from pypdf import PdfReader
from pypdf.constants import AnnotationDictionaryAttributes
import base64
from typing import Dict, List, Optional

class PDFFormExtractor:
    """Extract form fields from PDF, page-specific"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.reader = PdfReader(pdf_path)
        self.total_pages = len(self.reader.pages)
    
    def get_page_fields(self, page_number: int) -> Dict:
        """Get all form fields on a specific page"""
        page = self.reader.pages[page_number]
        fields = {}
        
        if not page.annotations:
            return fields
        
        for annot in page.annotations:
            annot_obj = annot.get_object()
            if annot_obj.get(AnnotationDictionaryAttributes.Subtype) == "/Widget":
                field_name = annot_obj.get("/T")
                field_type = annot_obj.get("/FT")
                field_value = annot_obj.get("/V", "")
                
                fields[field_name] = {
                    "type": field_type,
                    "value": field_value,
                    "rect": annot_obj.get("/Rect"),  # Position
                }
        
        return fields
    
    def get_all_fields(self) -> Dict:
        """Get all form fields across document"""
        return self.reader.get_fields()
    
    def get_page_as_image(self, page_number: int, dpi: int = 300) -> str:
        """Convert page to base64 image for GPT-4o Vision"""
        from pdf2image import convert_from_path
        
        images = convert_from_path(
            self.pdf_path,
            first_page=page_number + 1,
            last_page=page_number + 1,
            dpi=dpi
        )
        
        # Convert to base64
        import io
        buffer = io.BytesIO()
        images[0].save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return img_str
```

### AI Analysis with OpenAI GPT-4o Vision

```python
# services/ai_analyzer.py

from openai import OpenAI
from typing import Dict, List
import json
import logging

logger = logging.getLogger(__name__)

class OpenAIFormAnalyzer:
    """Use OpenAI GPT-4o Vision to analyze form and generate field values"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    def analyze_and_fill(
        self,
        page_image_base64: str,
        form_fields: Dict,
        context: str = ""
    ) -> Dict:
        """
        Analyze page and generate appropriate values for form fields
        
        Args:
            page_image_base64: Base64 encoded page image
            form_fields: Dict of field names and their properties
            context: Optional context about what to fill
        
        Returns:
            Dict mapping field names to generated values
        """
        
        # Build field description
        field_descriptions = []
        for name, props in form_fields.items():
            field_type = props.get("type", "unknown")
            current_value = props.get("value", "empty")
            field_descriptions.append(
                f"- {name} (type: {field_type}, current: {current_value})"
            )
        
        system_prompt = """You are an AI assistant specialized in analyzing PDF forms and generating appropriate field values.
Your task is to understand the form structure from the image and generate realistic, appropriate values for each field."""

        user_prompt = f"""Analyze this PDF form page and generate appropriate values for the detected fields.

FORM FIELDS DETECTED:
{chr(10).join(field_descriptions)}

CONTEXT: {context if context else "Fill with sample/realistic data appropriate for the form type"}

INSTRUCTIONS:
1. Look at the form layout and understand what type of form this is
2. Generate realistic values that make sense for each field type
3. For text fields, provide appropriate text (names, addresses, etc.)
4. For checkboxes/radio buttons, provide boolean values (true/false)
5. Only fill fields that are visible and relevant on this specific page
6. If a field should remain empty, omit it from the response

Respond with ONLY a JSON object in this exact format:
{{
    "field_name_1": "value",
    "field_name_2": true,
    "field_name_3": "another value"
}}

Do not include any markdown formatting, explanation, or additional text."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",  # GPT-4o with vision
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": user_prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{page_image_base64}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2000,
                temperature=0.7
            )
            
            # Parse response
            result_text = response.choices[0].message.content.strip()
            
            # Extract JSON from response (handle markdown code blocks)
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0].strip()
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0].strip()
            
            # Parse JSON
            filled_values = json.loads(result_text)
            
            logger.info(f"Successfully analyzed form, generated {len(filled_values)} field values")
            return filled_values
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from OpenAI response: {e}")
            logger.error(f"Response was: {result_text}")
            raise ValueError(f"Invalid JSON response from OpenAI: {e}")
        
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise
```

### Form Filling Service

```python
# services/pdf_filler.py

from pypdf import PdfReader, PdfWriter
from typing import Dict
import os
import logging

logger = logging.getLogger(__name__)

class PDFFormFiller:
    """Fill PDF forms with AI-generated values"""
    
    def fill_form(
        self,
        input_path: str,
        output_path: str,
        field_values: Dict,
        page_number: int = None
    ) -> str:
        """
        Fill PDF form with provided values
        
        Args:
            input_path: Path to input PDF
            output_path: Path to save filled PDF
            field_values: Dict of field names to values
            page_number: Specific page to fill (None = all pages)
        
        Returns:
            Path to filled PDF
        """
        
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        # Clone all pages
        writer.append(reader)
        
        # Fill fields on specified page or all pages
        if page_number is not None:
            logger.info(f"Filling fields on page {page_number}")
            writer.update_page_form_field_values(
                writer.pages[page_number],
                field_values,
                auto_regenerate=False
            )
        else:
            # Fill all pages
            logger.info("Filling fields on all pages")
            for page in writer.pages:
                writer.update_page_form_field_values(
                    page,
                    field_values,
                    auto_regenerate=False
                )
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Write to file
        with open(output_path, "wb") as output_file:
            writer.write(output_file)
        
        logger.info(f"Successfully saved filled PDF to {output_path}")
        return output_path
```

## Project Structure

```
pdf-form-filler/
├── backend/                     # Django application
│   ├── config/                  # Project settings
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── celery.py
│   │   └── wsgi.py
│   │
│   ├── apps/
│   │   └── ai_doc_filler/       # Main app
│   │       ├── __init__.py
│   │       ├── models.py        # Document, ProcessingJob models
│   │       ├── serializers.py   # DRF serializers
│   │       ├── views.py         # API endpoints
│   │       ├── urls.py          # App URLs
│   │       ├── admin.py         # Admin interface
│   │       ├── tasks.py         # Celery tasks
│   │       └── services/        # Business logic
│   │           ├── __init__.py
│   │           ├── pdf_extractor.py
│   │           ├── ai_analyzer.py
│   │           └── pdf_filler.py
│   │
│   ├── media/                   # Uploaded files
│   │   ├── uploads/
│   │   └── outputs/
│   │
│   ├── requirements.txt
│   └── manage.py
│
├── frontend/                    # Next.js 16 application
│   ├── app/                     # App Router
│   │   ├── layout.jsx           # Root layout
│   │   ├── page.jsx             # Home page
│   │   ├── pdf-form-filler/       # Route pages
│   │   │   └── page.jsx
│   │   └── globals.css          # Global styles
│   ├── components/              # React components
│   │   ├── PDFUpload.jsx
│   │   ├── PageSelector.jsx
│   │   ├── FieldMapper.jsx
│   │   ├── PDFPreview.jsx
│   │   └── Navbar.jsx
│   ├── hooks/                   # Custom React hooks
│   │   └── usePDFProcessor.js
│   ├── services/                # API service layer
│   │   └── api.js
│   ├── public/                  # Static assets
│   ├── package.json
│   ├── next.config.js           # Next.js configuration
│   ├── tailwind.config.js
│   └── jsconfig.json            # Path aliases
│
├── .env
├── .gitignore
└── README.md
```

## Local Development Setup (Linux/WSL)

### Prerequisites

```bash
# System requirements
- Ubuntu 20.04+ / WSL2 with Ubuntu
- Python 3.11+
- Node.js 18+
- PostgreSQL 16+
- Redis 7+
- Poppler utils
- uv (Python package manager)
- pnpm (Node.js package manager)
```

### 1. Install System Dependencies

```bash
# Update package list
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install -y python3.11 python3.11-venv python3-pip

# Install uv (Python package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh
# Add to PATH (add to ~/.bashrc for persistence)
export PATH="$HOME/.cargo/bin:$PATH"

# Install Node.js 18+ (using NodeSource)
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt install -y nodejs

# Install pnpm (Node.js package manager)
npm install -g pnpm

# Install PostgreSQL 16
sudo apt install -y postgresql-16 postgresql-contrib-16

# Install Redis
sudo apt install -y redis-server

# Install Poppler (for pdf2image)
sudo apt install -y poppler-utils

# Install additional dependencies
sudo apt install -y build-essential libpq-dev
```

### 2. Start Services

```bash
# Start PostgreSQL
sudo service postgresql start

# Start Redis
sudo service redis-server start

# Verify services are running
sudo service postgresql status
sudo service redis-server status

# For WSL, you may need to start services on each boot
# Add to ~/.bashrc for auto-start:
echo "sudo service postgresql start" >> ~/.bashrc
echo "sudo service redis-server start" >> ~/.bashrc
```

### 3. Database Setup

```bash
# Switch to postgres user
sudo -u postgres psql

# In PostgreSQL prompt:
CREATE DATABASE pdf_form_filler;
CREATE USER pdfuser WITH PASSWORD 'your_secure_password';
ALTER ROLE pdfuser SET client_encoding TO 'utf8';
ALTER ROLE pdfuser SET default_transaction_isolation TO 'read committed';
ALTER ROLE pdfuser SET timezone TO 'UTC';
GRANT ALL PRIVILEGES ON DATABASE pdf_form_filler TO pdfuser;

# Grant schema permissions (PostgreSQL 15+)
\c pdf_form_filler
GRANT ALL ON SCHEMA public TO pdfuser;

# Exit psql
\q
```

### 4. Backend Setup

**Note: This project uses `uv` for Python package management. Ensure `uv` is installed before proceeding.**

```bash
# Clone/navigate to project
cd ~/projects
mkdir pdf-form-filler
cd pdf-form-filler

# Create backend directory structure
mkdir -p backend/config backend/apps/ai_doc_filler/services backend/media/{uploads,outputs}

# Navigate to backend
cd backend

# Initialize uv project (creates virtual environment automatically)
uv init --python 3.11

# Create requirements.txt
cat > requirements.txt << 'EOF'
# Django Core
Django==5.0.1
djangorestframework==3.14.0
django-cors-headers==4.3.1
python-decouple==3.8

# Database
psycopg2-binary==2.9.9

# Task Queue
celery==5.3.4
redis==5.0.1

# PDF Processing
pypdf==3.17.4
pdf2image==1.16.3
Pillow==10.1.0

# AI
openai==1.7.0

# Utilities
python-dotenv==1.0.0

# Development
django-debug-toolbar==4.2.0
EOF

# Install dependencies using uv
uv pip install -r requirements.txt

# Create .env file
cat > .env << 'EOF'
# Django
DJANGO_SECRET_KEY=django-insecure-$(openssl rand -base64 32)
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DB_NAME=pdf_form_filler
DB_USER=pdfuser
DB_PASSWORD=your_secure_password
DB_HOST=localhost
DB_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/0

# OpenAI
OPENAI_API_KEY=your-openai-api-key-here

# Media
MEDIA_ROOT=media
MEDIA_URL=/media/

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
EOF

# Start Django project (using uv run to ensure correct Python environment)
uv run django-admin startproject config .

# Create app
uv run python manage.py startapp ai_doc_filler apps/ai_doc_filler

# Run migrations (after setting up models)
uv run python manage.py makemigrations
uv run python manage.py migrate

# Create superuser
uv run python manage.py createsuperuser
```

### 5. Frontend Setup

**Note: This project uses `pnpm` for Node.js package management and Next.js 16 for the frontend. Ensure `pnpm` is installed before proceeding.**

```bash
# Open new terminal, navigate to project root
cd ~/projects/pdf-form-filler

# Create Next.js app (using pnpm)
pnpm create next-app@16.0.7 frontend
# Select options:
# - TypeScript? No (using JavaScript)
# - ESLint? Yes
# - Tailwind CSS? Yes
# - App Router? Yes
# - src/ directory? No (using root-level structure)
# - import alias? @/*

cd frontend

# Install additional packages using pnpm
pnpm add axios react-dropzone react-pdf lucide-react

# Create .env.local file
cat > .env.local << 'EOF'
NEXT_PUBLIC_API_URL=http://localhost:8000
EOF

# Configure Tailwind (update tailwind.config.js)
cat > tailwind.config.js << 'EOF'
/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./app/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
    "./hooks/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
EOF

# Update app/globals.css to include Tailwind
cat > app/globals.css << 'EOF'
@import "tailwindcss";
EOF
```

### 6. Package.json Configuration

```json
{
  "name": "pdf-form-filler-frontend",
  "version": "1.0.0",
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "next lint"
  },
  "dependencies": {
    "next": "16.0.7",
    "react": "^19.2.0",
    "react-dom": "^19.2.0",
    "axios": "^1.13.2",
    "react-dropzone": "^14.3.8",
    "react-pdf": "^10.2.0",
    "lucide-react": "^0.556.0"
  },
  "devDependencies": {
    "@types/react": "^19.2.5",
    "@types/react-dom": "^19.2.3",
    "@tailwindcss/postcss": "^4.1.17",
    "autoprefixer": "^10.4.22",
    "eslint": "^9.39.1",
    "eslint-config-next": "16.0.7",
    "postcss": "^8.5.6",
    "tailwindcss": "^4.1.17"
  }
}
```

### 7. Running the Application

You'll need **4 terminal windows**:

**Terminal 1 - Django Backend:**
```bash
cd ~/projects/pdf-form-filler/backend
uv run python manage.py runserver
# Running at http://localhost:8000
```

**Terminal 2 - Celery Worker:**
```bash
cd ~/projects/pdf-form-filler/backend
uv run python -m celery -A config worker -l info
```

**Terminal 3 - Celery Beat (Optional - for scheduled tasks):**
```bash
cd ~/projects/pdf-form-filler/backend
uv run python -m celery -A config beat -l info
```

**Terminal 4 - Next.js Frontend:**
```bash
cd ~/projects/pdf-form-filler/frontend
pnpm run dev
# Running at http://localhost:3000
```

### 8. Verify Installation

```bash
# Test PostgreSQL connection
psql -U pdfuser -d pdf_form_filler -h localhost
# Enter password when prompted, should connect successfully

# Test Redis
redis-cli ping
# Should return: PONG

# Test Python packages
cd ~/projects/pdf-form-filler/backend
uv run python -c "from pypdf import PdfReader; from openai import OpenAI; print('✓ All packages installed')"

# Test Poppler
pdftoppm -v
# Should show version information
```

## Django Configuration

### settings.py

```python
# config/settings.py

import os
from pathlib import Path
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('DJANGO_SECRET_KEY')
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party
    'rest_framework',
    'corsheaders',
    
    # Local apps
    'apps.ai_doc_filler',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# CORS
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

CORS_ALLOW_CREDENTIALS = True

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST', default='localhost'),
        'PORT': config('DB_PORT', default='5432'),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Media Files
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
MEDIA_URL = '/media/'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Celery Configuration
CELERY_BROKER_URL = config('CELERY_BROKER_URL')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'

# OpenAI
OPENAI_API_KEY = config('OPENAI_API_KEY')

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
}

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'apps.ai_doc_filler': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}
```

### config/celery.py

```python
# config/celery.py

import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('pdf_form_filler')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
```

### config/__init__.py

```python
# config/__init__.py

from .celery import app as celery_app

__all__ = ('celery_app',)
```

### config/urls.py

```python
# config/urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('apps.ai_doc_filler.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

## Django Models

```python
# apps/ai_doc_filler/models.py

from django.db import models
import uuid

class Document(models.Model):
    """PDF document metadata"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    total_pages = models.IntegerField()
    file_size = models.BigIntegerField()
    
    class Meta:
        db_table = 'documents'
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.original_filename} ({self.total_pages} pages)"


class ProcessingJob(models.Model):
    """Track PDF processing jobs"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='jobs')
    page_number = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Extracted fields
    form_fields = models.JSONField(default=dict, blank=True)
    
    # AI-generated values
    filled_values = models.JSONField(default=dict, blank=True)
    
    # Context provided by user
    user_context = models.TextField(blank=True)
    
    # Output
    output_file_path = models.CharField(max_length=500, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Error tracking
    error_message = models.TextField(blank=True)
    
    class Meta:
        db_table = 'processed_documents'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Job {self.id} - {self.status}"
```

## Serializers

```python
# apps/ai_doc_filler/serializers.py

from rest_framework import serializers
from .models import Document, ProcessingJob

class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ['id', 'original_filename', 'uploaded_at', 'total_pages', 'file_size']
        read_only_fields = ['id', 'uploaded_at']


class ProcessingJobSerializer(serializers.ModelSerializer):
    document = DocumentSerializer(read_only=True)
    
    class Meta:
        model = ProcessingJob
        fields = [
            'id', 'document', 'page_number', 'status',
            'form_fields', 'filled_values', 'user_context',
            'output_file_path', 'created_at', 'updated_at',
            'completed_at', 'error_message'
        ]
        read_only_fields = [
            'id', 'status', 'form_fields', 'filled_values',
            'output_file_path', 'created_at', 'updated_at',
            'completed_at', 'error_message'
        ]
```

## API Views

```python
# apps/ai_doc_filler/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import FileResponse
from django.conf import settings
from .models import Document, ProcessingJob
from .serializers import DocumentSerializer, ProcessingJobSerializer
from .tasks import process_pdf_form
from pypdf import PdfReader
import os

class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all()
    serializer_class = DocumentSerializer
    parser_classes = (MultiPartParser, FormParser)
    
    def create(self, request):
        """Upload PDF document"""
        file = request.FILES.get('file')
        
        if not file:
            return Response(
                {"error": "No file provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not file.name.endswith('.pdf'):
            return Response(
                {"error": "Only PDF files are allowed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Save file
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.name)
        
        with open(file_path, 'wb+') as destination:
            for chunk in file.chunks():
                destination.write(chunk)
        
        # Extract metadata
        try:
            reader = PdfReader(file_path)
            total_pages = len(reader.pages)
        except Exception as e:
            return Response(
                {"error": f"Invalid PDF file: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        document = Document.objects.create(
            original_filename=file.name,
            file_path=file_path,
            total_pages=total_pages,
            file_size=file.size
        )
        
        serializer = self.get_serializer(document)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ProcessingJobViewSet(viewsets.ModelViewSet):
    queryset = ProcessingJob.objects.all()
    serializer_class = ProcessingJobSerializer
    
    def create(self, request):
        """Start PDF form processing"""
        document_id = request.data.get('document_id')
        page_number = request.data.get('page_number', 0)
        user_context = request.data.get('context', '')
        
        try:
            document = Document.objects.get(id=document_id)
        except Document.DoesNotExist:
            return Response(
                {"error": "Document not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Validate page number
        if page_number < 0 or page_number >= document.total_pages:
            return Response(
                {"error": f"Invalid page number. Must be between 0 and {document.total_pages - 1}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create job
        job = ProcessingJob.objects.create(
            document=document,
            page_number=page_number,
            user_context=user_context,
            status='pending'
        )
        
        # Start async processing
        process_pdf_form.delay(str(job.id))
        
        serializer = self.get_serializer(job)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Download filled PDF"""
        job = self.get_object()
        
        if job.status != 'completed':
            return Response(
                {"error": "Processing not completed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not os.path.exists(job.output_file_path):
            return Response(
                {"error": "File not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return FileResponse(
            open(job.output_file_path, 'rb'),
            as_attachment=True,
            filename=f"filled_{job.document.original_filename}"
        )
```

## URL Configuration

```python
# apps/ai_doc_filler/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DocumentViewSet, ProcessingJobViewSet

router = DefaultRouter()
router.register(r'documents', DocumentViewSet, basename='document')
router.register(r'jobs', ProcessingJobViewSet, basename='job')

urlpatterns = [
    path('', include(router.urls)),
]
```

## Celery Tasks

```python
# apps/ai_doc_filler/tasks.py

from celery import shared_task
from .models import ProcessingJob
from .services.pdf_extractor import PDFFormExtractor
from .services.ai_analyzer import OpenAIFormAnalyzer
from .services.pdf_filler import PDFFormFiller
from django.conf import settings
from django.utils import timezone
import logging
import os

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def process_pdf_form(self, job_id: str):
    """
    Async task to process PDF form
    1. Extract fields from specified page
    2. Analyze with OpenAI GPT-4o Vision
    3. Fill form
    4. Save output
    """
    
    try:
        job = ProcessingJob.objects.get(id=job_id)
        job.status = 'processing'
        job.save()
        
        document = job.document
        input_path = document.file_path
        
        logger.info(f"Starting job {job_id} for document {document.original_filename}, page {job.page_number}")
        
        # 1. Extract form fields
        logger.info(f"Extracting fields from page {job.page_number}")
        extractor = PDFFormExtractor(input_path)
        form_fields = extractor.get_page_fields(job.page_number)
        
        if not form_fields:
            logger.warning(f"No form fields found on page {job.page_number}")
            job.status = 'failed'
            job.error_message = "No form fields detected on specified page"
            job.save()
            return
        
        job.form_fields = form_fields
        job.save()
        
        logger.info(f"Found {len(form_fields)} fields: {list(form_fields.keys())}")
        
        # 2. Get page image for OpenAI
        logger.info(f"Converting page {job.page_number} to image")
        page_image = extractor.get_page_as_image(job.page_number)
        
        # 3. Analyze with OpenAI
        logger.info("Analyzing with OpenAI GPT-4o Vision")
        analyzer = OpenAIFormAnalyzer(settings.OPENAI_API_KEY)
        filled_values = analyzer.analyze_and_fill(
            page_image,
            form_fields,
            job.user_context
        )
        
        job.filled_values = filled_values
        job.save()
        
        logger.info(f"Generated values for {len(filled_values)} fields")
        
        # 4. Fill PDF
        logger.info("Filling PDF form")
        filler = PDFFormFiller()
        
        output_dir = os.path.join(settings.MEDIA_ROOT, 'outputs')
        os.makedirs(output_dir, exist_ok=True)
        output_filename = f"filled_{document.id}_{job.page_number}.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        filler.fill_form(
            input_path,
            output_path,
            filled_values,
            job.page_number
        )
        
        # 5. Update job
        job.output_file_path = output_path
        job.status = 'completed'
        job.completed_at = timezone.now()
        job.save()
        
        logger.info(f"Job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
        
        try:
            job = ProcessingJob.objects.get(id=job_id)
            job.status = 'failed'
            job.error_message = str(e)
            job.save()
        except:
            pass
        
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))
```

## Quick Start Commands

```bash
# Quick setup script - save as setup.sh
#!/bin/bash

# Start services
sudo service postgresql start
sudo service redis-server start

# Backend
cd backend
uv run python manage.py migrate
uv run python manage.py runserver &

# Celery
uv run python -m celery -A config worker -l info &

# Frontend
cd ../frontend
pnpm run dev &

echo "Application started!"
echo "Backend: http://localhost:8000"
echo "Frontend: http://localhost:3000"
```

Make it executable:
```bash
chmod +x setup.sh
./setup.sh
```

## Troubleshooting (Linux/WSL)

### Service Issues

**PostgreSQL won't start:**
```bash
# Check logs
sudo tail -f /var/log/postgresql/postgresql-16-main.log

# Restart service
sudo service postgresql restart

# Check status
sudo service postgresql status
```

**Redis won't start:**
```bash
# Check if running
sudo service redis-server status

# Restart
sudo service redis-server restart

# Check logs
sudo tail -f /var/log/redis/redis-server.log
```

### WSL-Specific Issues

**Services don't auto-start:**
```bash
# Add to ~/.bashrc
echo '
# Auto-start services
if service postgresql status 2>&1 | grep -q "is not running"; then
    sudo service postgresql start
fi
if service redis-server status 2>&1 | grep -q "is not running"; then
    sudo service redis-server start
fi
' >> ~/.bashrc

source ~/.bashrc
```

**Port already in use:**
```bash
# Find process using port 8000
sudo lsof -i :8000
# Kill process
sudo kill -9 <PID>

# Or use different port
python manage.py runserver 8001
```

### Common Errors

**pdf2image error:**
```bash
# Ensure poppler is installed
pdftoppm -v

# If not found, reinstall
sudo apt install --reinstall poppler-utils
```

**Permission denied on media folders:**
```bash
cd backend
chmod -R 755 media/
```

**Database connection refused:**
```bash
# Check if PostgreSQL is listening
sudo netstat -plnt | grep 5432

# Update pg_hba.conf if needed
sudo nano /etc/postgresql/16/main/pg_hba.conf
# Add: local all pdfuser md5
sudo service postgresql restart
```

## Development Tips

1. **Use tmux for multiple terminals:**
```bash
sudo apt install tmux
tmux new -s pdfapp
# Ctrl+B then " to split horizontally
# Ctrl+B then arrow keys to navigate
```

2. **Monitor logs in real-time:**
```bash
# Backend logs
tail -f backend/logs/django.log

# Celery logs
tail -f backend/logs/celery.log
```

3. **Database management:**
```bash
# Backup database
pg_dump -U pdfuser pdf_form_filler > backup.sql

# Restore database
psql -U pdfuser pdf_form_filler < backup.sql

# Reset database
python manage.py flush
```

## Next Steps

1. ✅ Install system dependencies
2. ✅ Set up database and Redis
3. ✅ Create Django project structure
4. ✅ Install Python packages
5. ✅ Configure Django settings
6. ✅ Create models and migrations
7. ✅ Set up Celery
8. ✅ Create React frontend
9. 🔄 Implement API endpoints
10. 🔄 Build React components
11. 🔄 Test with sample PDFs

---

**Last Updated**: December 2024  
**Version**: 1.0.0 (Linux/WSL Setup with OpenAI)