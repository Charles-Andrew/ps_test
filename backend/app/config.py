"""
FastAPI application settings using Pydantic Settings.
Replaces Django settings.py
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List, Union, Optional


class Settings(BaseSettings):
    """Application settings"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # Ignore extra environment variables that aren't in the model
    )
    
    # Base directory
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    
    # Security
    SECRET_KEY: str = "change-this-secret-key-in-production"
    DEBUG: bool = True
    
    # MongoDB
    MONGODB_URL: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "ai_document_services"
    
    # CORS - can be comma-separated string or list
    CORS_ORIGINS: Union[str, List[str]] = "http://localhost:3000,http://127.0.0.1:3000"
    CORS_ALLOW_CREDENTIALS: bool = True
    
    # Media Files
    MEDIA_ROOT: str = "media"
    MEDIA_URL: str = "/media/"
    
    # OpenAI
    OPENAI_API_KEY: str = "your-openai-api-key-here"
    OPENAI_MODEL: str = "gpt-5-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_EMBEDDING_DIM: int = 1024
    
    # Pinecone
    PINECONE_API_KEY: str = ""
    PINECONE_ENVIRONMENT: str = "us-east1-gcp"
    PINECONE_INDEX_NAME_RAG: str = "rag-assistant-2025"
    PINECONE_INDEX_NAME_DOC_EVALUATOR: str = "pr-test-doc-evaluator"
    
    # DSPy
    DSPY_OPTIMIZED_PROGRAM_PATH: Optional[str] = None
    
    # Celery Configuration
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    CELERY_ACCEPT_CONTENT: List[str] = ["json"]
    CELERY_TASK_SERIALIZER: str = "json"
    CELERY_RESULT_SERIALIZER: str = "json"
    CELERY_TIMEZONE: str = "UTC"
    CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP: bool = True
    
    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS_ORIGINS from string or list"""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v


# Create settings instance
settings = Settings()

# Ensure MEDIA_ROOT is absolute path
if not os.path.isabs(settings.MEDIA_ROOT):
    settings.MEDIA_ROOT = str(settings.BASE_DIR / settings.MEDIA_ROOT)

