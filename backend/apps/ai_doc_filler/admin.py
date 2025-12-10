# apps/ai_doc_filler/admin.py

from django.contrib import admin
from .models import Document, ProcessingJob

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['id', 'original_filename', 'total_pages', 'file_size', 'uploaded_at']
    list_filter = ['uploaded_at']
    search_fields = ['original_filename']

@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ['id', 'document', 'page_number', 'status', 'created_at', 'completed_at']
    list_filter = ['status', 'created_at']
    search_fields = ['document__original_filename']
    readonly_fields = ['created_at', 'updated_at']
