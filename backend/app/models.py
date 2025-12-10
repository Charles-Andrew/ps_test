"""
Beanie document models for MongoDB
Converted from Django models
"""
from beanie import Document as BeanieDocument, Link
from pydantic import Field
from datetime import datetime
from typing import Optional, Literal
import uuid


class Document(BeanieDocument):
    """PDF document metadata"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    original_filename: str
    file_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    total_pages: int
    file_size: int
    
    class Settings:
        name = "documents"  # Collection name
        indexes = [
            [("uploaded_at", -1)],  # Descending index for ordering
        ]
    
    def __str__(self) -> str:
        return f"{self.original_filename} ({self.total_pages} pages)"


class ProcessedDocuments(BeanieDocument):
    """Track PDF processing jobs"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    document_id: str  # Store document ID as string for Celery compatibility
    page_number: int
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    
    # Extracted fields
    form_fields: dict = Field(default_factory=dict)
    
    # AI-generated values
    filled_values: dict = Field(default_factory=dict)
    
    # Context provided by user
    user_context: str = ""
    
    # Output
    output_file_path: str = ""
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    
    # Error tracking
    error_message: str = ""
    
    class Settings:
        name = "processed_documents"  # Collection name
        indexes = [
            [("created_at", -1)],  # Descending index for ordering
            [("status", 1)],  # Index for filtering by status
            [("document_id", 1)],  # Index for document lookups
        ]
    
    def __str__(self) -> str:
        return f"Job {self.id} - {self.status}"

