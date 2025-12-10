# services/pdf_extractor.py

from pypdf import PdfReader
from pypdf.constants import AnnotationDictionaryAttributes
import base64
import os
import warnings
from typing import Dict, List, Optional

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
# Suppress CryptographyDeprecationWarning from cryptography library (used by pypdf)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass  # If cryptography is not installed, ignore

class PDFFormExtractor:
    """Extract form fields from PDF, page-specific"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        
        # Validate file exists
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        if not os.path.isfile(pdf_path):
            raise ValueError(f"Path is not a file: {pdf_path}")
        
        # Suppress warnings when reading PDF (may have non-standard structures)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            try:
                # Try with strict=False if supported (pypdf >= 3.0)
                self.reader = PdfReader(pdf_path, strict=False)
            except TypeError:
                # Fallback if strict parameter is not supported
                self.reader = PdfReader(pdf_path)
        self.total_pages = len(self.reader.pages)
    
    def get_page_fields(self, page_number: int) -> Dict:
        """Get all form fields on a specific page"""
        page = self.reader.pages[page_number]
        fields = {}
        
        if not page.annotations:
            return fields
        
        for annot in page.annotations:
            annot_obj = annot.get_object()
            if annot_obj.get(AnnotationDictionaryAttributes.Subtype) == "/Widget":
                field_name = annot_obj.get("/T")
                field_type = annot_obj.get("/FT")
                field_value = annot_obj.get("/V", "")
                
                fields[field_name] = {
                    "type": field_type,
                    "value": field_value,
                    "rect": annot_obj.get("/Rect"),  # Position
                }
        
        return fields
    
    def get_all_fields(self) -> Dict:
        """Get all form fields across document"""
        return self.reader.get_fields()
    
    def get_page_as_image(self, page_number: int, dpi: int = 300) -> str:
        """Convert page to base64 image for GPT-4o Vision"""
        from pdf2image import convert_from_path
        
        # Validate file exists before conversion
        if not os.path.exists(self.pdf_path):
            raise FileNotFoundError(f"PDF file not found: {self.pdf_path}")
        
        try:
            images = convert_from_path(
                self.pdf_path,
                first_page=page_number + 1,
                last_page=page_number + 1,
                dpi=dpi
            )
        except Exception as e:
            raise RuntimeError(f"Failed to convert PDF page to image: {str(e)}. Make sure poppler-utils is installed.")
        
        # Convert to base64
        import io
        buffer = io.BytesIO()
        images[0].save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return img_str

