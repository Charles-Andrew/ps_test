"""
Beanie document models for MongoDB
Converted from Django models
"""
from beanie import Document as BeanieDocument, Link
from pydantic import Field
from datetime import datetime
from typing import Optional, Literal, List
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


class KnowledgeBase(BeanieDocument):
    """Knowledge base for RAG documents"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    user_id: str = "default_user"  # Placeholder until auth is implemented
    name: str
    description: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "knowledge_bases"
        indexes = [
            [("user_id", 1), ("created_at", -1)],
            [("user_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.name} (KB {self.id})"


class RAGDocument(BeanieDocument):
    """Document uploaded to a knowledge base for RAG"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    kb_id: str
    user_id: str = "default_user"
    original_filename: str
    file_path: str
    total_chunks: int = 0
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    error_message: str = ""
    
    class Settings:
        name = "rag_documents"
        indexes = [
            [("kb_id", 1), ("created_at", -1)],
            [("user_id", 1), ("kb_id", 1)],
            [("status", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.original_filename} ({self.status})"


class DocumentChunk(BeanieDocument):
    """Chunk of a document for vector storage"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    document_id: str
    kb_id: str
    chunk_index: int
    text: str
    token_count: int
    metadata: dict = Field(default_factory=dict)  # page, section, etc.
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "document_chunks"
        indexes = [
            [("document_id", 1), ("chunk_index", 1)],
            [("kb_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"Chunk {self.chunk_index} of doc {self.document_id}"


class ChatSession(BeanieDocument):
    """Chat session for a knowledge base"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    kb_id: str
    user_id: str = "default_user"
    title: str = ""  # Auto-generated from first message
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "chat_sessions"
        indexes = [
            [("user_id", 1), ("kb_id", 1), ("updated_at", -1)],
            [("kb_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.title or 'Untitled'} (Session {self.id})"


class ChatMessage(BeanieDocument):
    """Message in a chat session"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    citations: List[str] = Field(default_factory=list)  # List of chunk IDs
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "chat_messages"
        indexes = [
            [("session_id", 1), ("created_at", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.role}: {self.content[:50]}..."

