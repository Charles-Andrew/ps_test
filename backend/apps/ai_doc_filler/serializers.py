# apps/ai_doc_filler/serializers.py

from rest_framework import serializers
from django.conf import settings
from .models import Document, ProcessingJob
import os

class DocumentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Document
        fields = ['id', 'original_filename', 'file_path', 'file_url', 'uploaded_at', 'total_pages', 'file_size']
        read_only_fields = ['id', 'uploaded_at', 'file_url']
    
    def get_file_url(self, obj):
        """Convert file_path to URL-accessible path"""
        if not obj.file_path:
            return None
        
        # If file_path is an absolute path, convert it to relative path
        if os.path.isabs(obj.file_path):
            # Get relative path from MEDIA_ROOT
            try:
                relative_path = os.path.relpath(obj.file_path, settings.MEDIA_ROOT)
                # Normalize path separators for URL
                relative_path = relative_path.replace('\\', '/')
                return f"{settings.MEDIA_URL}{relative_path}"
            except ValueError:
                # If paths are on different drives (Windows), try to extract from path
                if 'uploads' in obj.file_path:
                    parts = obj.file_path.split('uploads')
                    if len(parts) > 1:
                        normalized_part = parts[-1].replace('\\', '/')
                        return f"{settings.MEDIA_URL}uploads{normalized_part}"
                return None
        
        # If already a relative path, normalize and prepend MEDIA_URL
        # Normalize path separators
        normalized_path = obj.file_path.replace('\\', '/')
        # Remove leading slash if present
        if normalized_path.startswith('/'):
            normalized_path = normalized_path[1:]
        return f"{settings.MEDIA_URL}{normalized_path}"


class ProcessingJobSerializer(serializers.ModelSerializer):
    document = DocumentSerializer(read_only=True)
    
    class Meta:
        model = ProcessingJob
        fields = [
            'id', 'document', 'page_number', 'status',
            'form_fields', 'filled_values', 'user_context',
            'output_file_path', 'created_at', 'updated_at',
            'completed_at', 'error_message'
        ]
        read_only_fields = [
            'id', 'status', 'form_fields', 'filled_values',
            'output_file_path', 'created_at', 'updated_at',
            'completed_at', 'error_message'
        ]

