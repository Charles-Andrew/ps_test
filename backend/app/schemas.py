"""
Pydantic schemas for API request/response models
Replaces Django serializers
"""
from pydantic import BaseModel, computed_field
from datetime import datetime
from typing import Optional, Dict, List


class DocumentResponse(BaseModel):
    """Document response schema"""
    id: str
    original_filename: str
    file_path: str
    uploaded_at: datetime
    total_pages: int
    file_size: int
    
    @computed_field
    @property
    def file_url(self) -> str:
        """Convert file_path to URL-accessible path"""
        # Use API endpoint for file serving (matches FastAPI router prefix)
        return f"/api/v1/documents/{self.id}/file/"
    
    class Config:
        from_attributes = True


class DocumentCreate(BaseModel):
    """Document creation schema (for internal use)"""
    original_filename: str
    file_path: str
    total_pages: int
    file_size: int


class ProcessedDocumentsResponse(BaseModel):
    """Processing job response schema"""
    id: str
    document_id: str
    page_number: int
    status: str
    form_fields: Dict = {}
    filled_values: Dict = {}
    user_context: str = ""
    output_file_path: str = ""
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    error_message: str = ""
    
    # Include nested document if needed
    document: Optional[DocumentResponse] = None
    
    @computed_field
    @property
    def output_file_url(self) -> str:
        """Convert output_file_path to URL-accessible path"""
        # Use API endpoint for file serving (matches FastAPI router prefix)
        return f"/api/v1/jobs/{self.id}/file/"
    
    class Config:
        from_attributes = True


class ProcessedDocumentsCreate(BaseModel):
    """Processing job creation schema"""
    document_id: str
    page_number: int
    context: str = ""


class ProcessedDocumentsWithDocument(ProcessedDocumentsResponse):
    """Processing job response with nested document"""
    document: DocumentResponse


class ProcessedDocumentsUpdate(BaseModel):
    """Processing job update schema for updating filled_values"""
    filled_values: Dict


# RAG Schemas

class KnowledgeBaseCreate(BaseModel):
    """Knowledge base creation schema"""
    name: str
    description: str = ""


class KnowledgeBaseResponse(BaseModel):
    """Knowledge base response schema"""
    id: str
    user_id: str
    name: str
    description: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class RAGDocumentUpload(BaseModel):
    """RAG document upload schema"""
    kb_id: str


class RAGDocumentResponse(BaseModel):
    """RAG document response schema"""
    id: str
    kb_id: str
    user_id: str
    original_filename: str
    file_path: str
    total_chunks: int
    status: str
    created_at: datetime
    error_message: str = ""
    
    class Config:
        from_attributes = True


class ChunkResponse(BaseModel):
    """Document chunk response schema"""
    id: str
    document_id: str
    kb_id: str
    chunk_index: int
    text: str
    token_count: int
    metadata: Dict
    created_at: datetime
    
    class Config:
        from_attributes = True


class Citation(BaseModel):
    """Citation schema for chat responses"""
    chunk_id: str
    text: str
    metadata: Dict


class ChatRequest(BaseModel):
    """Chat message request schema"""
    message: str


class ChatResponse(BaseModel):
    """Chat message response schema"""
    message_id: str
    session_id: str
    role: str
    content: str
    citations: List[Citation] = []
    created_at: datetime
    
    class Config:
        from_attributes = True


class ChatSessionCreate(BaseModel):
    """Chat session creation schema"""
    kb_id: str
    title: Optional[str] = None


class ChatSessionResponse(BaseModel):
    """Chat session response schema"""
    id: str
    kb_id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ChatSessionWithMessages(ChatSessionResponse):
    """Chat session with messages"""
    messages: List[ChatResponse] = []


# Document Evaluation Schemas

class EvaluationDocumentResponse(BaseModel):
    """Evaluation document response schema"""
    id: str
    original_filename: str
    file_path: str
    uploaded_at: datetime
    total_pages: int
    file_size: int
    document_type: Optional[str] = None
    
    @computed_field
    @property
    def file_url(self) -> str:
        """Convert file_path to URL-accessible path"""
        return f"/api/v1/evaluation-documents/{self.id}/file/"
    
    class Config:
        from_attributes = True


class EvaluationDocumentCreate(BaseModel):
    """Evaluation document creation schema (for internal use)"""
    original_filename: str
    file_path: str
    total_pages: int
    file_size: int
    document_type: Optional[str] = None


class EvaluationCriterion(BaseModel):
    """Evaluation criterion schema"""
    name: str
    description: str
    weight: Optional[float] = 1.0  # Optional weight for weighted scoring


class EvaluationResultResponse(BaseModel):
    """Evaluation result response schema"""
    id: str
    evaluation_id: str
    criterion_name: str
    criterion_description: str
    score: float
    explanation: str
    highlights: Dict
    created_at: datetime
    
    class Config:
        from_attributes = True


class DocumentEvaluationCreate(BaseModel):
    """Document evaluation creation schema"""
    doc_a_id: Optional[str] = None  # Document A (requirements/criteria) - optional initially
    doc_b_id: Optional[str] = None  # Document B (service offerings) - optional initially


class DocumentEvaluationResponse(BaseModel):
    """Document evaluation response schema"""
    id: str
    doc_a_id: Optional[str] = None
    doc_b_id: Optional[str] = None
    user_id: str
    status: str
    session_status: str  # Session lifecycle status (active/completed)
    service_needs: List[str]
    evaluation_criteria: List[Dict]
    overall_score: Optional[float] = None
    criterion_scores: Dict[str, float]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    error_message: str = ""
    
    # Nested results
    results: List[EvaluationResultResponse] = []
    
    class Config:
        from_attributes = True

