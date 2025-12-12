"""
Celery task for PDF form processing
Migrated from Django to use MongoDB with async operations
"""
# Import celery app directly to ensure we use the configured instance
# This ensures we always use the same Celery app with proper Redis configuration
from celery_app import app as celery_app
from pymongo import AsyncMongoClient
import asyncio
from app.config import settings
from app.models import Document, ProcessedDocuments
from app.services.pdf_extractor import PDFFormExtractor
from app.services.ai_analyzer import OpenAIFormAnalyzer
from app.services.pdf_filler import PDFFormFiller
from app.database import resolve_mongodb_uri
from datetime import datetime
import logging
import os

logger = logging.getLogger(__name__)


async def _process_pdf_form_async(job_id: str):
    """
    Async function to process PDF form
    1. Extract fields from specified page
    2. Analyze with OpenAI
    3. Fill form
    4. Save output
    Uses PyMongo Async API instead of deprecated Motor
    """
    print(f"[ASYNC FUNCTION] Starting _process_pdf_form_async for job_id={job_id}")
    logger.info(f"Starting _process_pdf_form_async for job_id={job_id}")
    
    # Resolve MongoDB URI (handles SRV DNS resolution for WSL2 compatibility)
    resolved_uri = resolve_mongodb_uri(settings.MONGODB_URL)
    print(f"[ASYNC FUNCTION] MongoDB URI resolved: {resolved_uri[:50]}...")
    
    # Create MongoDB client for this task using PyMongo Async API
    client = AsyncMongoClient(resolved_uri)
    db = client[settings.DATABASE_NAME]
    
    try:
        # Initialize Beanie for this async context
        from beanie import init_beanie
        await init_beanie(
            database=db,
            document_models=[Document, ProcessedDocuments]
        )
        
        # Fetch job
        job = await ProcessedDocuments.get(job_id)
        if not job:
            logger.error(f"Job {job_id} not found")
            return
        
        # Update status to processing
        job.status = 'processing'
        job.updated_at = datetime.utcnow()
        await job.save()
        
        # Fetch document
        document = await Document.get(job.document_id)
        if not document:
            error_msg = f"Document {job.document_id} not found"
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        # Handle both absolute and relative paths
        if os.path.isabs(document.file_path):
            input_path = document.file_path
        else:
            input_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
        
        # Normalize the path
        input_path = os.path.normpath(input_path)
        
        # Enhanced logging for debugging
        logger.info(f"Resolved file path - stored: {document.file_path}, resolved: {input_path}")
        logger.info(f"MEDIA_ROOT: {settings.MEDIA_ROOT}, MEDIA_ROOT exists: {os.path.exists(settings.MEDIA_ROOT)}")
        logger.info(f"MEDIA_ROOT is absolute: {os.path.isabs(settings.MEDIA_ROOT)}")
        
        # Check if MEDIA_ROOT directory exists
        if not os.path.exists(settings.MEDIA_ROOT):
            error_msg = f"MEDIA_ROOT directory does not exist: {settings.MEDIA_ROOT}. Volume may not be mounted."
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        # Check if parent directory exists, create it if it doesn't
        input_dir = os.path.dirname(input_path)
        if not os.path.exists(input_dir):
            logger.warning(f"Upload directory does not exist: {input_dir}. Creating it now.")
            try:
                os.makedirs(input_dir, exist_ok=True)
                logger.info(f"Created upload directory: {input_dir}")
            except OSError as e:
                error_msg = f"Failed to create upload directory {input_dir}: {str(e)}"
                logger.error(error_msg)
                job.status = 'failed'
                job.error_message = error_msg
                job.updated_at = datetime.utcnow()
                await job.save()
                return
        
        # Validate file exists
        if not os.path.exists(input_path):
            # List files in the directory for debugging
            try:
                files_in_dir = os.listdir(input_dir)
                logger.error(f"File not found: {input_path}")
                logger.error(f"Files in directory {input_dir}: {files_in_dir[:10]}")  # Show first 10 files
            except Exception as e:
                logger.error(f"Could not list directory {input_dir}: {e}")
            
            error_msg = f"Input file not found: {input_path}. File may have been uploaded to a different machine instance."
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        logger.info(f"Input file verified - path: {input_path}, size: {os.path.getsize(input_path)} bytes")
        
        logger.info(f"Starting job {job_id} for document {document.original_filename}, page {job.page_number}")
        
        # 1. Extract form fields
        logger.info(f"Extracting fields from page {job.page_number}")
        try:
            extractor = PDFFormExtractor(input_path)
            form_fields = extractor.get_page_fields(job.page_number)
        except FileNotFoundError as e:
            error_msg = f"PDF file not found: {str(e)}"
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        except Exception as e:
            error_msg = f"Failed to extract form fields: {str(e)}"
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        if not form_fields:
            logger.warning(f"No form fields found on page {job.page_number}")
            job.status = 'failed'
            job.error_message = "No form fields detected on specified page"
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        job.form_fields = form_fields
        job.updated_at = datetime.utcnow()
        await job.save()
        
        logger.info(f"Found {len(form_fields)} fields: {list(form_fields.keys())}")
        
        # 2. Analyze with OpenAI
        logger.info("Analyzing form fields with OpenAI")
        analyzer = OpenAIFormAnalyzer(settings.OPENAI_API_KEY, settings.OPENAI_MODEL)
        filled_values = analyzer.analyze_and_fill(
            form_fields,
            job.user_context
        )
        
        job.filled_values = filled_values
        job.updated_at = datetime.utcnow()
        await job.save()
        
        logger.info(f"Generated values for {len(filled_values)} fields")
        
        # 3. Fill PDF
        logger.info("Filling PDF form")
        filler = PDFFormFiller()
        
        output_dir = os.path.join(settings.MEDIA_ROOT, 'outputs')
        os.makedirs(output_dir, exist_ok=True)
        # Use a shared output filename (without page number) so multiple pages can be filled in the same PDF
        output_filename = f"filled_{document.id}.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        # Check if there's already a filled PDF for this document (from processing previous pages)
        # If so, use it as input instead of the original document
        actual_input_path = input_path
        if os.path.exists(output_path):
            logger.info(f"Found existing filled PDF at {output_path}, using it as input for chaining pages")
            actual_input_path = output_path
        
        try:
            filler.fill_form(
                actual_input_path,
                output_path,
                filled_values,
                job.page_number,
                form_fields  # Pass form_fields so filler knows field types
            )
        except (FileNotFoundError, ValueError) as e:
            error_msg = f"Failed to fill PDF form: {str(e)}"
            logger.error(error_msg)
            job.status = 'failed'
            job.error_message = error_msg
            job.updated_at = datetime.utcnow()
            await job.save()
            return
        
        # 4. Update job
        job.output_file_path = output_path
        job.status = 'completed'
        job.completed_at = datetime.utcnow()
        job.updated_at = datetime.utcnow()
        await job.save()
        
        logger.info(f"Job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
        
        try:
            job = await ProcessedDocuments.get(job_id)
            if job:
                job.status = 'failed'
                job.error_message = str(e)
                job.updated_at = datetime.utcnow()
                await job.save()
        except Exception:
            pass
        
        raise
    
    finally:
        await client.close()


@celery_app.task(bind=True, max_retries=3, acks_late=True)
def process_pdf_form(self, job_id: str):
    """
    Celery task wrapper to process PDF form
    Runs async MongoDB operations in sync Celery context
    """
    print(f"[CELERY TASK] Task received: process_pdf_form for job_id={job_id}")
    logger.info(f"Task received: process_pdf_form for job_id={job_id}")
    logger.info(f"Task request: {self.request}")
    try:
        # Run async function in sync context
        print(f"[CELERY TASK] Starting async processing for job {job_id}")
        logger.info(f"Starting async processing for job {job_id}")
        asyncio.run(_process_pdf_form_async(job_id))
        print(f"[CELERY TASK] Task completed successfully for job {job_id}")
        logger.info(f"Task completed successfully for job {job_id}")
    except Exception as e:
        print(f"[CELERY TASK ERROR] Task {job_id} failed: {str(e)}")
        logger.error(f"Task {job_id} failed: {str(e)}", exc_info=True)
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

