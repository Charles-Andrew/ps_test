# apps/pdf_processor/serializers.py

from rest_framework import serializers
from .models import Document, ProcessingJob

class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ['id', 'original_filename', 'uploaded_at', 'total_pages', 'file_size']
        read_only_fields = ['id', 'uploaded_at']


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

