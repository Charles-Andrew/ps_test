"""
Celery configuration for FastAPI application
"""
from celery import Celery
from app.config import settings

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
)

# Autodiscover tasks - this will import and register all tasks in app.tasks
app.autodiscover_tasks(['app.tasks'], force=True)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task"""
    print(f'Request: {self.request!r}')

