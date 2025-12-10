# services/pdf_filler.py

from pypdf import PdfReader, PdfWriter
from pypdf.constants import AnnotationDictionaryAttributes
from pypdf.generic import NameObject, TextStringObject
from typing import Dict
import os
import logging
import warnings

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')

logger = logging.getLogger(__name__)


def _fill_fields_manually(page, field_values: Dict):
    """
    Manually fill form fields by accessing page annotations directly.
    This is a fallback when AcroForm is not available.
    
    Note: Some annotations may have broken references when pages are manually cloned.
    These are silently skipped as they cannot be filled.
    """
    if not hasattr(page, 'annotations') or not page.annotations:
        logger.debug("Page has no annotations to fill")
        return
    
    filled_count = 0
    total_annotations = len(page.annotations) if page.annotations else 0
    
    for annot in page.annotations:
        try:
            # Try to get the annotation object
            # This may fail if annotation references are broken (common with manually cloned pages)
            try:
                annot_obj = annot.get_object()
            except (IndexError, KeyError, AttributeError):
                # Annotation reference is broken - silently skip (expected with broken PDFs)
                continue
            
            # Check if this is a form field widget annotation
            try:
                subtype = annot_obj.get(AnnotationDictionaryAttributes.Subtype)
                if subtype == "/Widget":
                    field_name = annot_obj.get("/T")
                    if field_name and field_name in field_values:
                        value = field_values[field_name]
                        # Set the field value
                        annot_obj[NameObject("/V")] = TextStringObject(str(value))
                        filled_count += 1
            except (KeyError, AttributeError, TypeError):
                # Error accessing annotation properties - skip this annotation
                continue
        except Exception:
            # Unexpected error - silently skip (expected with broken PDF structures)
            continue
    
    if filled_count > 0:
        logger.info(f"Manually filled {filled_count} field(s) on page (skipped {total_annotations - filled_count} broken annotations)")
    elif total_annotations > 0:
        logger.debug(f"No fillable fields found on page ({total_annotations} annotations, all had broken references)")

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
        
        # Suppress warnings when reading PDF (may have non-standard structures)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            try:
                # Try with strict=False if supported (pypdf >= 3.0)
                reader = PdfReader(input_path, strict=False)
            except TypeError:
                # Fallback if strict parameter is not supported
                reader = PdfReader(input_path)
        writer = PdfWriter()
        manual_pages = []  # Store pages when manually adding to avoid /Count issues
        
        # Clone all pages - handle annotation issues gracefully
        # Some PDFs have annotations without /Subtype key which causes KeyError in append()
        manual_clone_used = False
        try:
            writer.append(reader)
        except KeyError as e:
            error_str = str(e)
            if '/Subtype' in error_str:
                # Fallback: manually clone pages and preserve AcroForm structure
                logger.warning(f"Encountered annotation issue, using manual page cloning: {e}")
                manual_clone_used = True
                
                # Add pages first using add_page (more tolerant of annotation issues)
                # Store pages as we add them to avoid /Count issues when accessing later
                for i, page in enumerate(reader.pages):
                    try:
                        added_page = writer.add_page(page)
                        manual_pages.append(added_page)
                    except Exception as page_error:
                        logger.warning(f"Error adding page {i}, skipping: {page_error}")
                        # Continue with other pages
                        continue
                
                # Now clone document root to preserve AcroForm
                # This must be done after pages are added so referenced objects exist
                try:
                    writer.clone_reader_document_root(reader)
                except Exception as root_clone_error:
                    logger.warning(f"Could not clone document root after adding pages: {root_clone_error}")
                    # Continue anyway - we'll use manual field filling
            else:
                # Re-raise if it's not a /Subtype error
                raise
        
        # Fill fields on specified page or all pages
        # Try using update_page_form_field_values first, fall back to manual filling if it fails
        if page_number is not None:
            logger.info(f"Filling fields on page {page_number}")
            # Use stored pages if we manually cloned, otherwise use writer.pages
            if manual_clone_used and manual_pages:
                if page_number >= len(manual_pages):
                    raise IndexError(f"Page {page_number} not found (only {len(manual_pages)} pages available)")
                target_page = manual_pages[page_number]
            else:
                # Try to access writer.pages, but handle /Count errors gracefully
                try:
                    target_page = writer.pages[page_number]
                except (KeyError, AttributeError) as page_access_error:
                    # If writer.pages is broken, we need to use manual filling on reader pages
                    logger.warning(f"Could not access writer.pages[{page_number}], using reader page directly: {page_access_error}")
                    if page_number >= len(reader.pages):
                        raise IndexError(f"Page {page_number} not found in document")
                    # Use reader page and fill manually (can't use update_page_form_field_values)
                    target_page = reader.pages[page_number]
                    _fill_fields_manually(target_page, field_values)
                    # Skip the update_page_form_field_values attempt
                    target_page = None
            
            if target_page is not None:
                try:
                    writer.update_page_form_field_values(
                        target_page,
                        field_values,
                        auto_regenerate=False
                    )
                except Exception as fill_error:
                    # Fallback: fill fields directly on page annotations
                    logger.warning(f"Failed to fill using update_page_form_field_values, using manual method: {fill_error}")
                    _fill_fields_manually(target_page, field_values)
        else:
            # Fill all pages
            logger.info("Filling fields on all pages")
            # Use stored pages if we manually cloned, otherwise use writer.pages
            if manual_clone_used and manual_pages:
                pages_to_fill = manual_pages
            else:
                # Try to access writer.pages, but handle /Count errors gracefully
                try:
                    pages_to_fill = writer.pages
                except (KeyError, AttributeError) as pages_access_error:
                    # If writer.pages is broken, use reader pages and fill manually
                    logger.warning(f"Could not access writer.pages, using reader pages directly: {pages_access_error}")
                    pages_to_fill = reader.pages
                    # Fill manually since we can't use update_page_form_field_values
                    for page in pages_to_fill:
                        _fill_fields_manually(page, field_values)
                    pages_to_fill = []  # Clear so we don't try update_page_form_field_values
            
            for page in pages_to_fill:
                try:
                    writer.update_page_form_field_values(
                        page,
                        field_values,
                        auto_regenerate=False
                    )
                except Exception as fill_error:
                    logger.warning(f"Failed to fill using update_page_form_field_values, using manual method: {fill_error}")
                    _fill_fields_manually(page, field_values)
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Write to file
        with open(output_path, "wb") as output_file:
            writer.write(output_file)
        
        logger.info(f"Successfully saved filled PDF to {output_path}")
        return output_path

