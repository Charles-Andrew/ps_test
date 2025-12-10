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
        """Convert file_path to URL-accessible path with CORS support"""
        if not obj.file_path:
            return None
        
        # Use the API endpoint that serves PDFs with proper CORS headers
        # This ensures PDF.js can load the files correctly
        # Construct URL directly: /api/documents/{id}/file/
        return f"/api/documents/{obj.id}/file/"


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

