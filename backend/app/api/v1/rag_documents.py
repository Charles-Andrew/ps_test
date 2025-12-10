"""
RAG Document API endpoints
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from typing import List, Optional
from app.models import RAGDocument, KnowledgeBase, DocumentChunk
from app.schemas import RAGDocumentUpload, RAGDocumentResponse
from app.config import settings
from app.tasks.rag_processing import process_rag_document
from pypdf import PdfReader
import os
import logging
import warnings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/rag-documents", tags=["rag-documents"])

# Suppress pypdf warnings
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass

DEFAULT_USER_ID = "default_user"


@router.post("/", response_model=RAGDocumentResponse, status_code=201)
async def upload_rag_document(
    file: UploadFile = File(...),
    kb_id: str = Query(..., description="Knowledge base ID")
):
    """Upload a document to a knowledge base"""
    if not file.filename or not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Verify knowledge base exists and user has access
    kb = await KnowledgeBase.get(kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    if kb.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Save file
    upload_dir = os.path.join(settings.MEDIA_ROOT, 'rag_documents')
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique filename
    import uuid
    file_ext = os.path.splitext(file.filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(upload_dir, unique_filename)
    
    try:
        # Save uploaded file
        with open(file_path, 'wb') as destination:
            content = await file.read()
            destination.write(content)
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Extract metadata
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            try:
                reader = PdfReader(file_path, strict=False)
            except TypeError:
                reader = PdfReader(file_path)
            total_pages = len(reader.pages)
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=400, detail=f"Invalid PDF file: {str(e)}")
    
    # Store relative path from MEDIA_ROOT
    relative_path = os.path.relpath(file_path, settings.MEDIA_ROOT)
    relative_path = relative_path.replace('\\', '/')
    
    # Create document record
    document = RAGDocument(
        kb_id=kb_id,
        user_id=DEFAULT_USER_ID,
        original_filename=file.filename,
        file_path=relative_path,
        status="pending"
    )
    await document.insert()
    
    # Trigger async processing
    process_rag_document.delay(document.id)
    
    logger.info(f"Uploaded RAG document: {document.id} for KB: {kb_id}")
    return RAGDocumentResponse.model_validate(document)


@router.get("/", response_model=List[RAGDocumentResponse])
async def list_rag_documents(
    kb_id: Optional[str] = Query(None, description="Filter by knowledge base ID")
):
    """List RAG documents"""
    query = RAGDocument.find(RAGDocument.user_id == DEFAULT_USER_ID)
    
    if kb_id:
        query = query.find(RAGDocument.kb_id == kb_id)
    
    documents = await query.sort(-RAGDocument.created_at).to_list()
    
    return [RAGDocumentResponse.model_validate(doc) for doc in documents]


@router.get("/{doc_id}", response_model=RAGDocumentResponse)
async def get_rag_document(doc_id: str):
    """Get a specific RAG document"""
    document = await RAGDocument.get(doc_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return RAGDocumentResponse.model_validate(document)


@router.delete("/{doc_id}", status_code=204)
async def delete_rag_document(doc_id: str):
    """Delete a RAG document and all its chunks"""
    document = await RAGDocument.get(doc_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete chunks from database
    chunks = await DocumentChunk.find(
        DocumentChunk.document_id == doc_id
    ).to_list()
    
    # Delete chunks from Pinecone
    from app.services.pinecone_service import delete_chunks
    chunk_ids = [chunk.id for chunk in chunks]
    if chunk_ids:
        try:
            await delete_chunks(document.user_id, document.kb_id, chunk_ids)
        except Exception as e:
            logger.warning(f"Failed to delete chunks from Pinecone: {e}")
    
    # Delete chunks from database
    for chunk in chunks:
        await chunk.delete()
    
    # Delete file
    if document.file_path:
        file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError as e:
                logger.warning(f"Failed to delete file {file_path}: {e}")
    
    # Delete document
    await document.delete()
    
    logger.info(f"Deleted RAG document: {doc_id}")
    return None

