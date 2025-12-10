# apps/pdf_processor/models.py

from django.db import models
import uuid

class Document(models.Model):
    """PDF document metadata"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    total_pages = models.IntegerField()
    file_size = models.BigIntegerField()
    
    class Meta:
        db_table = 'documents'
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.original_filename} ({self.total_pages} pages)"


class ProcessingJob(models.Model):
    """Track PDF processing jobs"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='jobs')
    page_number = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Extracted fields
    form_fields = models.JSONField(default=dict, blank=True)
    
    # AI-generated values
    filled_values = models.JSONField(default=dict, blank=True)
    
    # Context provided by user
    user_context = models.TextField(blank=True)
    
    # Output
    output_file_path = models.CharField(max_length=500, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Error tracking
    error_message = models.TextField(blank=True)
    
    class Meta:
        db_table = 'processing_jobs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Job {self.id} - {self.status}"
