# Tasks package
# Import tasks to ensure they're registered with Celery
from . import pdf_processing  # noqa: F401
from . import rag_processing  # noqa: F401
from . import document_evaluation  # noqa: F401

