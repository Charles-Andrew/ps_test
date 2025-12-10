# apps/ai_doc_filler/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import FileResponse, HttpResponse, Http404
from django.conf import settings
from django.views.decorators.cache import cache_control
from .models import Document, ProcessingJob
from .serializers import DocumentSerializer, ProcessingJobSerializer
from .tasks import process_pdf_form
from pypdf import PdfReader
import os
import warnings

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')

class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all()
    serializer_class = DocumentSerializer
    parser_classes = (MultiPartParser, FormParser)
    
    def create(self, request):
        """Upload PDF document"""
        file = request.FILES.get('file')
        
        if not file:
            return Response(
                {"error": "No file provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not file.name.endswith('.pdf'):
            return Response(
                {"error": "Only PDF files are allowed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Save file
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.name)
        
        try:
            with open(file_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)
        except OSError as e:
            return Response(
                {"error": f"Failed to save file: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Verify file was saved
        if not os.path.exists(file_path):
            return Response(
                {"error": "File was not saved successfully"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Extract metadata
        try:
            # Suppress warnings when reading PDF (may have non-standard structures)
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                try:
                    # Try with strict=False if supported (pypdf >= 3.0)
                    reader = PdfReader(file_path, strict=False)
                except TypeError:
                    # Fallback if strict parameter is not supported
                    reader = PdfReader(file_path)
                total_pages = len(reader.pages)
        except FileNotFoundError:
            return Response(
                {"error": f"File not found after upload: {file_path}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        except Exception as e:
            return Response(
                {"error": f"Invalid PDF file: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Store relative path from MEDIA_ROOT for easier URL generation
        # This makes it easier to generate URLs while still being able to reconstruct absolute path
        relative_path = os.path.relpath(file_path, settings.MEDIA_ROOT)
        relative_path = relative_path.replace('\\', '/')  # Normalize for URLs
        
        document = Document.objects.create(
            original_filename=file.name,
            file_path=relative_path,  # Store relative path for URL generation
            total_pages=total_pages,
            file_size=file.size
        )
        
        serializer = self.get_serializer(document)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ProcessingJobViewSet(viewsets.ModelViewSet):
    queryset = ProcessingJob.objects.all()
    serializer_class = ProcessingJobSerializer
    
    def create(self, request):
        """Start PDF form processing"""
        document_id = request.data.get('document_id')
        page_number = request.data.get('page_number', 0)
        user_context = request.data.get('context', '')
        
        try:
            document = Document.objects.get(id=document_id)
        except Document.DoesNotExist:
            return Response(
                {"error": "Document not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Validate page number
        if page_number < 0 or page_number >= document.total_pages:
            return Response(
                {"error": f"Invalid page number. Must be between 0 and {document.total_pages - 1}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create job
        job = ProcessingJob.objects.create(
            document=document,
            page_number=page_number,
            user_context=user_context,
            status='pending'
        )
        
        # Start async processing
        process_pdf_form.delay(str(job.id))
        
        serializer = self.get_serializer(job)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Download filled PDF"""
        job = self.get_object()
        
        if job.status != 'completed':
            return Response(
                {"error": "Processing not completed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not os.path.exists(job.output_file_path):
            return Response(
                {"error": "File not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return FileResponse(
            open(job.output_file_path, 'rb'),
            as_attachment=True,
            filename=f"filled_{job.document.original_filename}"
        )


@api_view(['GET', 'OPTIONS'])
@cache_control(max_age=3600)
def serve_pdf(request, document_id):
    """Serve PDF file with proper CORS headers for PDF.js"""
    import logging
    logger = logging.getLogger(__name__)
    
    # Handle CORS preflight
    if request.method == 'OPTIONS':
        response = HttpResponse()
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Range, Content-Type'
        response['Access-Control-Max-Age'] = '3600'
        return response
    
    try:
        document = Document.objects.get(id=document_id)
        logger.debug(f"Serving PDF for document {document_id}: {document.original_filename}")
    except Document.DoesNotExist:
        logger.error(f"Document not found: {document_id}")
        raise Http404("Document not found")
    
    # Construct full file path
    if os.path.isabs(document.file_path):
        file_path = document.file_path
    else:
        file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
    
    # Normalize path separators
    file_path = os.path.normpath(file_path)
    
    if not os.path.exists(file_path):
        raise Http404("File not found")
    
    # Verify it's a PDF file by checking the header
    try:
        with open(file_path, 'rb') as f:
            header = f.read(4)
            if header != b'%PDF':
                logger.error(f"File {file_path} does not have valid PDF header. Got: {header}")
                raise Http404("File is not a valid PDF")
            logger.debug(f"PDF header validated for {file_path}")
    except IOError as e:
        logger.error(f"Error reading file {file_path}: {e}")
        raise Http404("Error reading file")
    
    # Get file size
    file_size = os.path.getsize(file_path)
    
    # Handle Range requests for PDF.js (supports partial content)
    range_header = request.META.get('HTTP_RANGE', '').strip()
    if range_header and range_header.startswith('bytes='):
        try:
            # Parse range header (e.g., "bytes=0-1023" or "bytes=0-")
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
                    response = HttpResponse(status=416)  # Range Not Satisfiable
                    response['Content-Range'] = f'bytes */{file_size}'
                    response['Access-Control-Allow-Origin'] = '*'
                    return response
                
                # Read the requested range
                length = end - start + 1
                with open(file_path, 'rb') as f:
                    f.seek(start)
                    content = f.read(length)
                
                response = HttpResponse(content, status=206, content_type='application/pdf')
                response['Content-Range'] = f'bytes {start}-{end}/{file_size}'
                response['Content-Length'] = str(length)
            else:
                # Invalid range format, serve full file
                raise ValueError("Invalid range format")
        except (ValueError, IndexError) as e:
            # If range parsing fails, fall through to serve full file
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to parse range header '{range_header}': {e}, serving full file")
            range_header = None
    
    if not range_header or not range_header.startswith('bytes='):
        # Serve full file
        try:
            with open(file_path, 'rb') as f:
                file_content = f.read()
                # Verify we read the complete file
                if len(file_content) != file_size:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"File size mismatch: expected {file_size}, got {len(file_content)}")
                    raise Http404("File read error")
                
                response = HttpResponse(file_content, content_type='application/pdf')
                response['Content-Length'] = str(file_size)
        except IOError as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error reading file {file_path}: {e}")
            raise Http404("Error reading file")
    
    # Add CORS headers for PDF.js
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
    response['Access-Control-Allow-Headers'] = 'Range, Content-Type'
    response['Accept-Ranges'] = 'bytes'
    # Cache control
    response['Cache-Control'] = 'public, max-age=3600'
    # Ensure content is not compressed or modified
    response['Content-Encoding'] = 'identity'
    # Disable any response modification
    response['X-Content-Type-Options'] = 'nosniff'
    
    logger.debug(f"Successfully serving PDF: {file_path}, size: {file_size} bytes")
    return response
