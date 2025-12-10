# services/pdf_filler.py

from pypdf import PdfReader, PdfWriter
from typing import Dict
import os
import logging

logger = logging.getLogger(__name__)

class PDFFormFiller:
    """Fill PDF forms with AI-generated values"""
    
    def fill_form(
        self,
        input_path: str,
        output_path: str,
        field_values: Dict,
        page_number: int = None
    ) -> str:
        """
        Fill PDF form with provided values
        
        Args:
            input_path: Path to input PDF
            output_path: Path to save filled PDF
            field_values: Dict of field names to values
            page_number: Specific page to fill (None = all pages)
        
        Returns:
            Path to filled PDF
        """
        
        # Validate input file exists
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input PDF file not found: {input_path}")
        
        if not os.path.isfile(input_path):
            raise ValueError(f"Input path is not a file: {input_path}")
        
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        # Clone all pages
        writer.append(reader)
        
        # Fill fields on specified page or all pages
        if page_number is not None:
            logger.info(f"Filling fields on page {page_number}")
            writer.update_page_form_field_values(
                writer.pages[page_number],
                field_values,
                auto_regenerate=False
            )
        else:
            # Fill all pages
            logger.info("Filling fields on all pages")
            for page in writer.pages:
                writer.update_page_form_field_values(
                    page,
                    field_values,
                    auto_regenerate=False
                )
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Write to file
        with open(output_path, "wb") as output_file:
            writer.write(output_file)
        
        logger.info(f"Successfully saved filled PDF to {output_path}")
        return output_path

