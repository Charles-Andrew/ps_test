"""
Pydantic schemas for API request/response models
Replaces Django serializers
"""
from pydantic import BaseModel, computed_field
from datetime import datetime
from typing import Optional, Dict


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

