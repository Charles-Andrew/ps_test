"""
Document API endpoints
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Request, Response, Query
from fastapi.responses import FileResponse, StreamingResponse
from typing import List, Optional, Literal
from app.models import Document, ProcessedDocuments
from app.schemas import DocumentResponse, DocumentCreate
from app.config import settings
from pypdf import PdfReader
import os
import warnings
import logging
import uuid

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
# Suppress CryptographyDeprecationWarning from cryptography library (used by pypdf)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass  # If cryptography is not installed, ignore


@router.post("/", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    document_type: Optional[Literal["a", "b", "A", "B"]] = Query(None, description="Document type for evaluation (a or b). Used to organize files into separate folders.")
):
    """Upload PDF document"""
    if not file.filename or not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Determine upload directory based on document type
    base_upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
    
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
    
    # Create document with the pre-generated ID
    document = Document(
        id=document_id,
        original_filename=file.filename,
        file_path=relative_path,
        total_pages=total_pages,
        file_size=len(content)
    )
    await document.insert()
    
    return DocumentResponse.model_validate(document)


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(skip: int = 0, limit: int = 100):
    """List all documents with pagination"""
    documents = await Document.find_all().sort(-Document.uploaded_at).skip(skip).limit(limit).to_list()
    return [DocumentResponse.model_validate(doc) for doc in documents]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str):
    """Get a specific document"""
    document = await Document.get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentResponse.model_validate(document)


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: str):
    """Delete a document and all associated processing jobs and output files"""
    document = await Document.get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Find all ProcessedDocuments records for this document
    jobs = await ProcessedDocuments.find({'document_id': document_id}).to_list()
    
    # Delete all output files associated with jobs
    for job in jobs:
        if job.output_file_path and os.path.exists(job.output_file_path):
            try:
                os.remove(job.output_file_path)
                logger.info(f"Deleted output file: {job.output_file_path}")
            except OSError as e:
                logger.warning(f"Failed to delete output file {job.output_file_path}: {e}")
                # Continue even if file deletion fails
    
    # Delete the shared output file (filled_{document.id}.pdf)
    output_dir = os.path.join(settings.MEDIA_ROOT, 'outputs')
    shared_output_file = os.path.join(output_dir, f'filled_{document.id}.pdf')
    if os.path.exists(shared_output_file):
        try:
            os.remove(shared_output_file)
            logger.info(f"Deleted shared output file: {shared_output_file}")
        except OSError as e:
            logger.warning(f"Failed to delete shared output file {shared_output_file}: {e}")
    
    # Delete all ProcessedDocuments records
    if jobs:
        for job in jobs:
            await job.delete()
        logger.info(f"Deleted {len(jobs)} processing job(s) for document {document_id}")
    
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
    logger.info(f"Deleted document {document_id}")
    
    return None


@router.get("/{document_id}/file/")
async def serve_pdf(document_id: str, request: Request):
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
        document = await Document.get(document_id)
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

