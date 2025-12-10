# apps/pdf_processor/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DocumentViewSet, ProcessingJobViewSet

router = DefaultRouter()
router.register(r'documents', DocumentViewSet, basename='document')
router.register(r'jobs', ProcessingJobViewSet, basename='job')

urlpatterns = [
    path('', include(router.urls)),
]

