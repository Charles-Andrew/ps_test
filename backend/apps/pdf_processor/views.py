# apps/pdf_processor/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import FileResponse
from django.conf import settings
from .models import Document, ProcessingJob
from .serializers import DocumentSerializer, ProcessingJobSerializer
from .tasks import process_pdf_form
from pypdf import PdfReader
import os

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
        
        with open(file_path, 'wb+') as destination:
            for chunk in file.chunks():
                destination.write(chunk)
        
        # Extract metadata
        try:
            reader = PdfReader(file_path)
            total_pages = len(reader.pages)
        except Exception as e:
            return Response(
                {"error": f"Invalid PDF file: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        document = Document.objects.create(
            original_filename=file.name,
            file_path=file_path,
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
