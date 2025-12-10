"""
Processing job API endpoints
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from typing import List, Optional
from app.models import Document, ProcessedDocuments
from app.schemas import ProcessedDocumentsResponse, ProcessedDocumentsCreate, ProcessedDocumentsWithDocument, DocumentResponse, ProcessedDocumentsUpdate
from app.tasks.pdf_processing import process_pdf_form
from app.services.pdf_filler import PDFFormFiller
from app.config import settings
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.post("/", response_model=ProcessedDocumentsResponse, status_code=201)
async def create_job(job_data: ProcessedDocumentsCreate):
    """Start PDF form processing"""
    document_id = job_data.document_id
    page_number = job_data.page_number
    user_context = job_data.context
    
    # Fetch document
    document = await Document.get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Validate page number
    if page_number < 0 or page_number >= document.total_pages:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid page number. Must be between 0 and {document.total_pages - 1}"
        )
    
    # Create job
    job = ProcessedDocuments(
        document_id=document_id,
        page_number=page_number,
        user_context=user_context,
        status='pending'
    )
    await job.insert()
    
    # Start async processing
    try:
        logger.info(f"Queuing task for job {job.id}")
        # Ensure connection is established before calling delay
        from celery_app import app as celery_app
        with celery_app.connection() as conn:
            conn.ensure_connection(max_retries=3)
        task_result = process_pdf_form.delay(str(job.id))
        logger.info(f"Task queued successfully. Task ID: {task_result.id}, Task name: {process_pdf_form.name}")
    except Exception as e:
        # If Celery/Redis is unavailable, log error but still return the job
        # The job can be processed later when Redis is available
        logger.error(f"Failed to queue processing task: {e}. Job {job.id} created but not queued.", exc_info=True)
        logger.warning("Make sure Redis is running and Celery worker is started")
        # Optionally update job status to indicate it needs to be manually triggered
        job.status = 'pending'
        await job.save()
    
    return ProcessedDocumentsResponse.model_validate(job)


@router.get("/", response_model=List[ProcessedDocumentsResponse])
async def list_jobs(skip: int = 0, limit: int = 100, document_id: Optional[str] = None, status: Optional[str] = None):
    """List processing jobs with pagination and optional filtering by document_id and status"""
    # Build filter conditions
    filter_conditions = {}
    if document_id:
        filter_conditions['document_id'] = document_id
    if status:
        filter_conditions['status'] = status
    
    # Apply filters if any
    if filter_conditions:
        query = ProcessedDocuments.find(filter_conditions)
    else:
        query = ProcessedDocuments.find_all()
    
    jobs = await query.sort(-ProcessedDocuments.created_at).skip(skip).limit(limit).to_list()
    return [ProcessedDocumentsResponse.model_validate(job) for job in jobs]


@router.get("/{job_id}", response_model=ProcessedDocumentsWithDocument)
async def get_job(job_id: str):
    """Get a specific processing job with document details"""
    job = await ProcessedDocuments.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Fetch document
    document = await Document.get(job.document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Create response with nested document
    job_dict = job.model_dump()
    job_dict['document'] = DocumentResponse.model_validate(document)
    
    return ProcessedDocumentsWithDocument.model_validate(job_dict)


@router.patch("/{job_id}", response_model=ProcessedDocumentsResponse)
async def update_job(job_id: str, update_data: ProcessedDocumentsUpdate):
    """Update job's filled_values and re-save the PDF file"""
    job = await ProcessedDocuments.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != 'completed':
        raise HTTPException(status_code=400, detail="Can only update completed jobs")
    
    # Fetch document
    document = await Document.get(job.document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Handle both absolute and relative paths
    if os.path.isabs(document.file_path):
        input_path = document.file_path
    else:
        input_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
    
    # Validate file exists
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"PDF file not found: {input_path}")
    
    # Update filled_values
    job.filled_values = update_data.filled_values
    job.updated_at = datetime.utcnow()
    
    # Re-save the PDF with updated values
    try:
        filler = PDFFormFiller()
        
        # Get form_fields from job (should be stored during initial processing)
        form_fields = job.form_fields if hasattr(job, 'form_fields') and job.form_fields else {}
        
        # Use the output file path if it exists, otherwise use the original input path
        if job.output_file_path and os.path.exists(job.output_file_path):
            output_path = job.output_file_path
        else:
            # Save to outputs directory
            output_dir = os.path.join(settings.MEDIA_ROOT, 'outputs')
            os.makedirs(output_dir, exist_ok=True)
            output_filename = f"filled_{document.id}_{job.page_number}.pdf"
            output_path = os.path.join(output_dir, output_filename)
        
        filler.fill_form(
            input_path,
            output_path,
            update_data.filled_values,
            job.page_number,
            form_fields  # Pass form_fields so filler knows field types for checkboxes
        )
        
        job.output_file_path = output_path
        await job.save()
        
        logger.info(f"Updated job {job_id} with new filled_values and saved PDF")
        
    except Exception as e:
        logger.error(f"Failed to save PDF with updated values: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save PDF: {str(e)}")
    
    return ProcessedDocumentsResponse.model_validate(job)


@router.get("/{job_id}/file/")
async def serve_job_pdf(job_id: str, request: Request):
    """Serve job output PDF file with proper CORS headers and range request support for PDF.js"""
    # Handle CORS preflight
    if request.method == "OPTIONS":
        response = Response()
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Range, Content-Type"
        response.headers["Access-Control-Max-Age"] = "3600"
        return response
    
    try:
        job = await ProcessedDocuments.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Get document to find the file path
    document = await Document.get(job.document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Use the job's output_file_path if available, otherwise fall back to document file path
    if job.output_file_path and os.path.exists(job.output_file_path):
        file_path = job.output_file_path
    else:
        # Fallback to document file path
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
    
    filename = f"filled_{document.original_filename}" if document else f"filled_{job_id}.pdf"
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
        headers=headers,
        filename=filename
    )


@router.get("/{job_id}/download")
async def download_filled_pdf(job_id: str):
    """Download filled PDF"""
    job = await ProcessedDocuments.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != 'completed':
        raise HTTPException(status_code=400, detail="Processing not completed")
    
    # Get document to find the file path
    document = await Document.get(job.document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Use the job's output_file_path if available, otherwise fall back to document file path
    if job.output_file_path and os.path.exists(job.output_file_path):
        file_path = job.output_file_path
    else:
        # Fallback to document file path
        if os.path.isabs(document.file_path):
            file_path = document.file_path
        else:
            file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    filename = f"filled_{document.original_filename}" if document else f"filled_{job_id}.pdf"
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=filename,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.delete("/{job_id}", status_code=204)
async def delete_job(job_id: str):
    """Delete a processing job and its associated output file"""
    job = await ProcessedDocuments.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Delete the output file if it exists
    if job.output_file_path and os.path.exists(job.output_file_path):
        try:
            os.remove(job.output_file_path)
            logger.info(f"Deleted output file: {job.output_file_path}")
        except OSError as e:
            logger.warning(f"Failed to delete output file {job.output_file_path}: {e}")
            # Continue with job deletion even if file deletion fails
    
    # Delete the job from database
    await job.delete()
    logger.info(f"Deleted job {job_id}")
    
    return None

