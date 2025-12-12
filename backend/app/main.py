"""
FastAPI application entry point
"""
import warnings
import logging

# Suppress pypdf and cryptography warnings (must be done FIRST, before any other imports)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning, module='pypdf')
except ImportError:
    pass  # If cryptography is not installed, ignore

# Suppress all warnings from pypdf module
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
warnings.filterwarnings('ignore', category=DeprecationWarning, module='pypdf')

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db, close_db
from app.api.v1 import documents, jobs, knowledge_bases, rag_documents, chat, document_evaluations, evaluation_documents

# Import Celery app to ensure it's initialized
# This ensures the Celery connection is established when FastAPI starts
from celery_app import app as celery_app  # noqa: F401

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Suppress MongoDB debug logs
logging.getLogger('pymongo').setLevel(logging.WARNING)
logging.getLogger('pymongo.topology').setLevel(logging.WARNING)
logging.getLogger('pymongo.serverSelection').setLevel(logging.WARNING)
logging.getLogger('pymongo.connection').setLevel(logging.WARNING)

# Suppress watchfiles debug logs (used by uvicorn --reload)
logging.getLogger('watchfiles.main').setLevel(logging.WARNING)
logging.getLogger('watchfiles').setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Store MongoDB client for shutdown
mongodb_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown"""
    # Startup
    global mongodb_client
    logger.info("Starting FastAPI application...")
    try:
        mongodb_client = await init_db()
        logger.info(f"Connected to MongoDB: {settings.DATABASE_NAME}")
    except Exception as e:
        logger.warning(f"Failed to connect to MongoDB: {e}")
        logger.warning("Application will continue without database connection")
        mongodb_client = None
    
    # Test Celery/Redis connection
    try:
        # Establish connection to Redis by accessing the broker connection
        # This ensures the connection pool is initialized
        with celery_app.connection() as conn:
            conn.ensure_connection(max_retries=3)
        logger.info("Celery/Redis connection established")
    except Exception as e:
        logger.warning(f"Failed to connect to Celery/Redis: {e}")
        logger.warning("Celery tasks may fail until Redis is available")
    
    yield
    
    # Shutdown
    logger.info("Shutting down FastAPI application...")
    if mongodb_client:
        mongodb_client.close()
        logger.info("MongoDB connection closed")


# Create FastAPI app
app = FastAPI(
    title="PDF Form Filler & RAG Assistant API",
    description="AI-powered PDF form filling and RAG document chat assistant API",
    version="1.1.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers (prefixes are already defined in router files)
app.include_router(documents.router)
app.include_router(jobs.router)
app.include_router(knowledge_bases.router)
app.include_router(rag_documents.router)
app.include_router(chat.router)
app.include_router(evaluation_documents.router)
app.include_router(document_evaluations.router)

# Mount static files for media
if settings.MEDIA_ROOT:
    import os
    media_path = settings.MEDIA_ROOT
    if os.path.exists(media_path):
        app.mount(settings.MEDIA_URL, StaticFiles(directory=media_path), name="media")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "PDF Form Filler & RAG Assistant API",
        "version": "1.1.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.get("/health/keepalive")
async def keepalive():
    """
    Keep-alive endpoint for long-running tasks.
    Tasks can ping this endpoint periodically during execution to prevent
    Fly.io from autostopping the machine during active task processing.
    """
    return {"status": "alive", "message": "Machine is active"}

