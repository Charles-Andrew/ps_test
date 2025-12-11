"""
Evaluation Document API endpoints
Separate from PDF filler documents
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Request, Response, Query
from fastapi.responses import FileResponse, StreamingResponse
from typing import List, Optional, Literal
from app.models import EvaluationDocument, DocumentEvaluation
from app.schemas import EvaluationDocumentResponse, EvaluationDocumentCreate
from app.config import settings
from pypdf import PdfReader
import os
import warnings
import logging
import uuid

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/evaluation-documents", tags=["evaluation-documents"])

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
# Suppress CryptographyDeprecationWarning from cryptography library (used by pypdf)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass  # If cryptography is not installed, ignore


@router.post("/", response_model=EvaluationDocumentResponse, status_code=201)
async def upload_evaluation_document(
    file: UploadFile = File(...),
    document_type: Optional[Literal["a", "b", "A", "B"]] = Query(None, description="Document type for evaluation (a or b). Used to organize files into separate folders."),
    evaluation_id: Optional[str] = Query(None, description="Evaluation ID to link this document to")
):
    """Upload PDF document for document evaluator"""
    if not file.filename or not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Determine upload directory - use separate directory for evaluation documents
    base_upload_dir = os.path.join(settings.MEDIA_ROOT, 'evaluation_uploads')
    
    # If document_type is specified, create subfolder for organization
    if document_type:
        # Normalize to lowercase
        doc_type = document_type.lower()
        if doc_type == 'a':
            upload_dir = os.path.join(base_upload_dir, 'document_a')
        elif doc_type == 'b':
            upload_dir = os.path.join(base_upload_dir, 'document_b')
        else:
            upload_dir = base_upload_dir
    else:
        upload_dir = base_upload_dir
    
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique filename to prevent overwrites
    # Use UUID to ensure uniqueness while preserving original filename for display
    document_id = str(uuid.uuid4())
    original_name, ext = os.path.splitext(file.filename)
    # Sanitize filename to prevent path traversal issues
    safe_original_name = "".join(c for c in original_name if c.isalnum() or c in (' ', '-', '_', '.'))[:100]
    unique_filename = f"{document_id}_{safe_original_name}{ext}"
    file_path = os.path.join(upload_dir, unique_filename)
    
    try:
        # Save uploaded file
        with open(file_path, 'wb') as destination:
            content = await file.read()
            destination.write(content)
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Verify file was saved
    if not os.path.exists(file_path):
        raise HTTPException(status_code=500, detail="File was not saved successfully")
    
    # Extract metadata
    try:
        # Suppress warnings when reading PDF
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            try:
                reader = PdfReader(file_path, strict=False)
            except TypeError:
                reader = PdfReader(file_path)
            total_pages = len(reader.pages)
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail=f"File not found after upload: {file_path}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid PDF file: {str(e)}")
    
    # Store relative path from MEDIA_ROOT
    relative_path = os.path.relpath(file_path, settings.MEDIA_ROOT)
    relative_path = relative_path.replace('\\', '/')  # Normalize for URLs
    
    # Normalize document_type
    normalized_doc_type = document_type.lower() if document_type else None
    
    # Create document with the pre-generated ID
    document = EvaluationDocument(
        id=document_id,
        original_filename=file.filename,
        file_path=relative_path,
        total_pages=total_pages,
        file_size=len(content),
        document_type=normalized_doc_type
    )
    await document.insert()
    
    # Link document to evaluation if evaluation_id is provided
    if evaluation_id:
        evaluation = await DocumentEvaluation.get(evaluation_id)
        if not evaluation:
            raise HTTPException(status_code=404, detail="Evaluation not found")
        
        # Validate that evaluation belongs to default_user
        if evaluation.user_id != "default_user":
            raise HTTPException(status_code=403, detail="Evaluation does not belong to default_user")
        
        # Link document based on document_type
        if normalized_doc_type == 'a':
            evaluation.doc_a_id = document_id
        elif normalized_doc_type == 'b':
            evaluation.doc_b_id = document_id
        
        await evaluation.save()
        logger.info(f"Linked document {document_id} (type: {normalized_doc_type}) to evaluation {evaluation_id}")
    
    return EvaluationDocumentResponse.model_validate(document)


@router.get("/", response_model=List[EvaluationDocumentResponse])
async def list_evaluation_documents(
    skip: int = 0, 
    limit: int = 100,
    document_type: Optional[Literal["a", "b", "A", "B"]] = Query(None, description="Filter by document type")
):
    """List all evaluation documents with pagination"""
    query = EvaluationDocument.find_all()
    
    # Filter by document type if provided
    if document_type:
        normalized_type = document_type.lower()
        query = query.find(EvaluationDocument.document_type == normalized_type)
    
    documents = await query.sort(-EvaluationDocument.uploaded_at).skip(skip).limit(limit).to_list()
    return [EvaluationDocumentResponse.model_validate(doc) for doc in documents]


@router.get("/{document_id}", response_model=EvaluationDocumentResponse)
async def get_evaluation_document(document_id: str):
    """Get a specific evaluation document"""
    document = await EvaluationDocument.get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return EvaluationDocumentResponse.model_validate(document)


@router.delete("/{document_id}", status_code=204)
async def delete_evaluation_document(document_id: str):
    """Delete an evaluation document and clear references from evaluations"""
    document = await EvaluationDocument.get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Find and update evaluations that reference this document
    evaluations_with_doc_a = await DocumentEvaluation.find(
        DocumentEvaluation.doc_a_id == document_id
    ).to_list()
    
    evaluations_with_doc_b = await DocumentEvaluation.find(
        DocumentEvaluation.doc_b_id == document_id
    ).to_list()
    
    # Clear references from evaluations
    for evaluation in evaluations_with_doc_a:
        evaluation.doc_a_id = None
        await evaluation.save()
        logger.info(f"Cleared doc_a_id from evaluation {evaluation.id}")
    
    for evaluation in evaluations_with_doc_b:
        evaluation.doc_b_id = None
        await evaluation.save()
        logger.info(f"Cleared doc_b_id from evaluation {evaluation.id}")
    
    # Delete the original document file
    if document.file_path:
        file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Deleted document file: {file_path}")
            except OSError as e:
                logger.warning(f"Failed to delete document file {file_path}: {e}")
                # Continue even if file deletion fails
    
    # Delete the document record
    await document.delete()
    logger.info(f"Deleted evaluation document {document_id}")
    
    return None


@router.get("/{document_id}/file/")
async def serve_evaluation_pdf(document_id: str, request: Request):
    """Serve PDF file with proper CORS headers and range request support for PDF.js"""
    # Handle CORS preflight
    if request.method == "OPTIONS":
        response = Response()
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Range, Content-Type"
        response.headers["Access-Control-Max-Age"] = "3600"
        return response
    
    try:
        document = await EvaluationDocument.get(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Construct full file path
    if os.path.isabs(document.file_path):
        file_path = document.file_path
    else:
        file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
    
    file_path = os.path.normpath(file_path)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    # Verify it's a PDF file
    try:
        with open(file_path, 'rb') as f:
            header = f.read(4)
            if header != b'%PDF':
                logger.error(f"File {file_path} does not have valid PDF header")
                raise HTTPException(status_code=404, detail="File is not a valid PDF")
    except IOError as e:
        logger.error(f"Error reading file {file_path}: {e}")
        raise HTTPException(status_code=404, detail="Error reading file")
    
    file_size = os.path.getsize(file_path)
    
    # Handle Range requests
    range_header = request.headers.get('range', '').strip()
    if range_header and range_header.startswith('bytes='):
        try:
            range_str = range_header.replace('bytes=', '').strip()
            range_parts = range_str.split('-')
            
            if len(range_parts) == 2:
                start_str = range_parts[0].strip()
                end_str = range_parts[1].strip()
                
                start = int(start_str) if start_str else 0
                end = int(end_str) if end_str else file_size - 1
                
                # Ensure valid range
                if start < 0:
                    start = 0
                if end >= file_size:
                    end = file_size - 1
                if start > end:
                    response = Response(status_code=416)
                    response.headers["Content-Range"] = f'bytes */{file_size}'
                    response.headers["Access-Control-Allow-Origin"] = "*"
                    return response
                
                # Read the requested range
                length = end - start + 1
                
                def iterfile():
                    with open(file_path, 'rb') as f:
                        f.seek(start)
                        remaining = length
                        while remaining:
                            chunk_size = min(8192, remaining)
                            chunk = f.read(chunk_size)
                            if not chunk:
                                break
                            remaining -= len(chunk)
                            yield chunk
                
                headers = {
                    "Content-Range": f'bytes {start}-{end}/{file_size}',
                    "Content-Length": str(length),
                    "Accept-Ranges": "bytes",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "GET, OPTIONS",
                    "Access-Control-Allow-Headers": "Range, Content-Type",
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Pragma": "no-cache",
                    "Expires": "0",
                    "Content-Encoding": "identity",
                    "X-Content-Type-Options": "nosniff",
                }
                
                return StreamingResponse(
                    iterfile(),
                    status_code=206,
                    headers=headers,
                    media_type="application/pdf"
                )
        except (ValueError, IndexError) as e:
            logger.warning(f"Failed to parse range header '{range_header}': {e}, serving full file")
    
    # Serve full file
    headers = {
        "Accept-Ranges": "bytes",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Range, Content-Type",
        "Cache-Control": "public, max-age=3600",
        "Content-Encoding": "identity",
        "X-Content-Type-Options": "nosniff",
    }
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
        headers=headers,
        filename=document.original_filename
    )

