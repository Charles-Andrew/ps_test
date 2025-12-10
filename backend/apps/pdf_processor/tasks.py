# apps/pdf_processor/tasks.py

from celery import shared_task
from .models import ProcessingJob
from .services.pdf_extractor import PDFFormExtractor
from .services.ai_analyzer import OpenAIFormAnalyzer
from .services.pdf_filler import PDFFormFiller
from django.conf import settings
from django.utils import timezone
import logging
import os

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def process_pdf_form(self, job_id: str):
    """
    Async task to process PDF form
    1. Extract fields from specified page
    2. Analyze with OpenAI GPT-4o Vision
    3. Fill form
    4. Save output
    """
    
    try:
        job = ProcessingJob.objects.get(id=job_id)
        job.status = 'processing'
        job.save()
        
        document = job.document
        input_path = document.file_path
        
        logger.info(f"Starting job {job_id} for document {document.original_filename}, page {job.page_number}")
        
        # 1. Extract form fields
        logger.info(f"Extracting fields from page {job.page_number}")
        extractor = PDFFormExtractor(input_path)
        form_fields = extractor.get_page_fields(job.page_number)
        
        if not form_fields:
            logger.warning(f"No form fields found on page {job.page_number}")
            job.status = 'failed'
            job.error_message = "No form fields detected on specified page"
            job.save()
            return
        
        job.form_fields = form_fields
        job.save()
        
        logger.info(f"Found {len(form_fields)} fields: {list(form_fields.keys())}")
        
        # 2. Get page image for OpenAI
        logger.info(f"Converting page {job.page_number} to image")
        page_image = extractor.get_page_as_image(job.page_number)
        
        # 3. Analyze with OpenAI
        logger.info("Analyzing with OpenAI GPT-4o Vision")
        analyzer = OpenAIFormAnalyzer(settings.OPENAI_API_KEY)
        filled_values = analyzer.analyze_and_fill(
            page_image,
            form_fields,
            job.user_context
        )
        
        job.filled_values = filled_values
        job.save()
        
        logger.info(f"Generated values for {len(filled_values)} fields")
        
        # 4. Fill PDF
        logger.info("Filling PDF form")
        filler = PDFFormFiller()
        
        output_dir = os.path.join(settings.MEDIA_ROOT, 'outputs')
        os.makedirs(output_dir, exist_ok=True)
        output_filename = f"filled_{document.id}_{job.page_number}.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        filler.fill_form(
            input_path,
            output_path,
            filled_values,
            job.page_number
        )
        
        # 5. Update job
        job.output_file_path = output_path
        job.status = 'completed'
        job.completed_at = timezone.now()
        job.save()
        
        logger.info(f"Job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
        
        try:
            job = ProcessingJob.objects.get(id=job_id)
            job.status = 'failed'
            job.error_message = str(e)
            job.save()
        except:
            pass
        
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

