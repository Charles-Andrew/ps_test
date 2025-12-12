"""
Celery configuration for FastAPI application
"""
from celery import Celery
from celery.signals import worker_ready
from app.config import settings
import os
import logging

logger = logging.getLogger(__name__)

# Create Celery app
app = Celery('ai_document_services')

# Configure Celery
app.conf.update(
    broker_url=settings.CELERY_BROKER_URL,
    result_backend=settings.CELERY_RESULT_BACKEND,
    broker_transport='redis',  # Explicitly use Redis transport
    accept_content=settings.CELERY_ACCEPT_CONTENT,
    task_serializer=settings.CELERY_TASK_SERIALIZER,
    result_serializer=settings.CELERY_RESULT_SERIALIZER,
    timezone=settings.CELERY_TIMEZONE,
    broker_connection_retry_on_startup=settings.CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP,
    # Task recovery settings for long-running tasks
    task_acks_late=True,  # Acknowledge tasks only after completion (prevents task loss on worker shutdown)
    worker_prefetch_multiplier=1,  # Don't hoard tasks - process one at a time
    task_reject_on_worker_lost=True,  # Requeue tasks if worker dies unexpectedly
    worker_max_tasks_per_child=50,  # Prevent memory leaks by recycling workers periodically
)

# Autodiscover tasks - this will import and register all tasks in app.tasks
app.autodiscover_tasks(['app.tasks'], force=True)


@worker_ready.connect
def create_media_directories(**kwargs):
    """
    Create media directories when Celery worker starts.
    This ensures directories exist even if worker runs on a different machine than the API server.
    """
    try:
        # Ensure MEDIA_ROOT exists
        if not os.path.exists(settings.MEDIA_ROOT):
            os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
            logger.info(f"Created MEDIA_ROOT directory: {settings.MEDIA_ROOT}")
        
        # Create common subdirectories
        common_dirs = [
            os.path.join(settings.MEDIA_ROOT, 'uploads'),
            os.path.join(settings.MEDIA_ROOT, 'uploads', 'document_a'),
            os.path.join(settings.MEDIA_ROOT, 'uploads', 'document_b'),
            os.path.join(settings.MEDIA_ROOT, 'outputs'),
            os.path.join(settings.MEDIA_ROOT, 'evaluation_uploads'),
            os.path.join(settings.MEDIA_ROOT, 'rag_documents'),
        ]
        
        for directory in common_dirs:
            if not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)
                logger.info(f"Created directory: {directory}")
        
        logger.info("Media directories initialized successfully")
    except Exception as e:
        logger.error(f"Failed to create media directories: {e}", exc_info=True)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task"""
    print(f'Request: {self.request!r}')

