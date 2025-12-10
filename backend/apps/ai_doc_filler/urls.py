# apps/ai_doc_filler/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DocumentViewSet, ProcessingJobViewSet, serve_pdf

router = DefaultRouter()
router.register(r'documents', DocumentViewSet, basename='document')
router.register(r'jobs', ProcessingJobViewSet, basename='job')

urlpatterns = [
    path('', include(router.urls)),
    path('documents/<uuid:document_id>/file/', serve_pdf, name='document-file'),
]

