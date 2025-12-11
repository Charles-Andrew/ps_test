"""
Beanie document models for MongoDB
Converted from Django models
"""
from beanie import Document as BeanieDocument, Link
from pydantic import Field
from datetime import datetime
from typing import Optional, Literal, List, Dict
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
        name = "pdf_form_documents"  # Collection name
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
        name = "pdf_form_jobs"  # Collection name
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
        name = "rag_knowledge_bases"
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
    """Chunk of a document for vector storage (RAG feature)"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    document_id: str
    kb_id: str
    chunk_index: int
    text: str
    token_count: int
    metadata: dict = Field(default_factory=dict)  # page, section, etc.
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "rag_document_chunks"
        indexes = [
            [("document_id", 1), ("chunk_index", 1)],
            [("kb_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"Chunk {self.chunk_index} of doc {self.document_id}"


class EvaluationChunk(BeanieDocument):
    """Chunk of a document for document evaluation feature (separate from RAG chunks)"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    document_id: str  # EvaluationDocument ID
    evaluation_id: str  # DocumentEvaluation ID (used as kb_id equivalent)
    chunk_index: int
    text: str
    token_count: int
    metadata: dict = Field(default_factory=dict)  # document_type, filename, etc.
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "eval_chunks"  # Separate collection from rag_document_chunks
        indexes = [
            [("document_id", 1), ("chunk_index", 1)],
            [("evaluation_id", 1)],  # Index for finding all chunks for an evaluation
            [("evaluation_id", 1), ("document_id", 1)],  # Compound index for efficient queries
        ]
    
    def __str__(self) -> str:
        return f"Evaluation Chunk {self.chunk_index} of doc {self.document_id}"


class ChatSession(BeanieDocument):
    """Chat session for a knowledge base"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    kb_id: str
    user_id: str = "default_user"
    title: str = ""  # Auto-generated from first message
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "rag_chat_sessions"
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
        name = "rag_chat_messages"
        indexes = [
            [("session_id", 1), ("created_at", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.role}: {self.content[:50]}..."


class EvaluationDocument(BeanieDocument):
    """PDF document metadata for document evaluator feature"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    original_filename: str
    file_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    total_pages: int
    file_size: int
    document_type: Optional[Literal["a", "b", "A", "B"]] = None  # Document type for evaluation (a or b)
    
    class Settings:
        name = "eval_documents"  # Collection name
        indexes = [
            [("uploaded_at", -1)],  # Descending index for ordering
            [("document_type", 1)],  # Index for filtering by document type
        ]
    
    def __str__(self) -> str:
        return f"{self.original_filename} ({self.total_pages} pages)"


class DocumentEvaluation(BeanieDocument):
    """Document evaluation job metadata"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    doc_a_id: Optional[str] = None  # Document A (requirements/criteria) - optional initially
    doc_b_id: Optional[str] = None  # Document B (service offerings) - optional initially
    user_id: str = "default_user"
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    session_status: Literal["active", "completed"] = "active"  # Session lifecycle status
    
    # Extracted criteria from Document A
    service_needs: List[str] = Field(default_factory=list)
    evaluation_criteria: List[Dict] = Field(default_factory=list)  # List of criterion dicts
    
    # Overall scores
    overall_score: Optional[float] = None  # Average of all criterion scores
    criterion_scores: Dict[str, float] = Field(default_factory=dict)  # criterion_name -> score
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    
    # Error tracking
    error_message: str = ""
    
    class Settings:
        name = "eval_evaluations"
        indexes = [
            [("user_id", 1), ("created_at", -1)],
            [("user_id", 1), ("session_status", 1), ("created_at", -1)],  # For active evaluation lookup
            [("status", 1)],
            [("doc_a_id", 1)],
            [("doc_b_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"Evaluation {self.id} - {self.status}"


class EvaluationResult(BeanieDocument):
    """Per-criterion evaluation result with explanations"""
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), alias="_id")
    evaluation_id: str
    criterion_name: str
    criterion_description: str = ""
    score: float  # 0-100
    explanation: str
    highlights: Dict = Field(default_factory=dict)  # matches, mismatches, etc.
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "eval_results"
        indexes = [
            [("evaluation_id", 1), ("criterion_name", 1)],
            [("evaluation_id", 1)],
        ]
    
    def __str__(self) -> str:
        return f"{self.criterion_name}: {self.score}/100"

