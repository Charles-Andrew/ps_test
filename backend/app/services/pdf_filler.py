# services/pdf_filler.py

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject
from typing import Dict, Optional
import os
import logging
import warnings

# Suppress pypdf warnings about invalid PDF structures (non-fatal)
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')

logger = logging.getLogger(__name__)

class PDFFormFiller:
    """Fill PDF forms with AI-generated values"""
    
    def fill_form(
        self,
        input_path: str,
        output_path: str,
        field_values: Dict,
        page_number: int = None,
        form_fields: Optional[Dict] = None
    ) -> str:
        """
        Fill PDF form with provided values
        
        Args:
            input_path: Path to input PDF
            output_path: Path to save filled PDF
            field_values: Dict of field names to values
            page_number: Specific page to fill (None = all pages)
            form_fields: Optional dict of field metadata (from PDFFormExtractor)
                        Used to determine field types for proper value conversion
        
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
        
        # Clone all pages
        writer.append(reader)
        
        # Get field type information from PDF or passed form_fields
        # Read all fields from PDF to determine types
        pdf_fields = reader.get_fields() if hasattr(reader, 'get_fields') else {}
        
        # Convert field values to appropriate types based on field type
        # Checkboxes need NameObject("/Yes") or NameObject("/Off")
        # Text fields need TextStringObject or strings
        converted_field_values = {}
        checkbox_count = 0
        text_count = 0
        
        for field_name, value in field_values.items():
            if value is None:
                continue
            
            # Determine field type from multiple sources
            field_type = None
            field_flags = None
            
            # First try form_fields if provided
            if form_fields and field_name in form_fields:
                field_type = form_fields[field_name].get('type')
            
            # Then try reading from PDF fields
            if not field_type and pdf_fields and field_name in pdf_fields:
                pdf_field = pdf_fields[field_name]
                if hasattr(pdf_field, 'field_type'):
                    field_type = pdf_field.field_type
                elif isinstance(pdf_field, dict):
                    field_type = pdf_field.get('/FT')
                    field_flags = pdf_field.get('/Ff', 0)
            
            # Determine if this is a checkbox
            # Checkboxes are /Btn fields with /Ff flag 0x10000 (Pushbutton flag NOT set)
            is_checkbox = False
            if field_type == '/Btn':
                # If we have flags, check if it's NOT a pushbutton (which means it's a checkbox)
                # Pushbutton has flag 0x10000, checkbox doesn't
                if field_flags is not None:
                    is_checkbox = not (field_flags & 0x10000)
                else:
                    # If no flags available, assume it's a checkbox (most /Btn fields are checkboxes)
                    # This is safe because pushbuttons are rare and usually have explicit flags
                    is_checkbox = True
            
            # Convert value based on field type
            if is_checkbox:
                # Checkbox: need to determine the actual export value from appearance dictionary
                # Common export values are /Yes, /On, /1, etc.
                export_value = None
                
                # Try to get export value from form_fields metadata or PDF
                if form_fields and field_name in form_fields:
                    # Check if we can get appearance info (would need to read from PDF)
                    pass
                
                # For now, try common export values
                # We'll determine the actual value when updating annotations
                if value is True or value == "Yes" or (isinstance(value, str) and value.lower() in ['true', 'yes', '1']):
                    # Store as True - we'll determine actual export value when updating
                    converted_field_values[field_name] = True
                else:
                    converted_field_values[field_name] = False
                checkbox_count += 1
            elif isinstance(value, bool):
                # Boolean value but not a checkbox - convert to string
                converted_field_values[field_name] = "Yes" if value else "Off"
                text_count += 1
            else:
                # Text field: use string (pypdf will convert to TextStringObject)
                converted_field_values[field_name] = str(value)
                text_count += 1
        
        logger.info(f"Converted {len(converted_field_values)} field values (checkboxes: {checkbox_count}, text: {text_count})")
        logger.debug(f"Field names to fill: {list(converted_field_values.keys())[:10]}...")  # Log first 10
        
        # First, update checkboxes directly via annotations to set both /V and /AS
        # This must be done BEFORE update_page_form_field_values to ensure values persist
        # Checkboxes need BOTH /V (value) and /AS (appearance state) to appear checked
        # Field names in PDF may be fully qualified (e.g., "topmostSubform[0].Page9[0].PrimeA[0]")
        try:
            # Get checkbox fields that need to be updated (stored as True/False)
            checkbox_updates = {name: val for name, val in converted_field_values.items() 
                               if isinstance(val, bool)}
            
            if checkbox_updates and page_number is not None:
                # Update checkboxes on the specific page via annotations
                target_page = writer.pages[page_number]
                updated_checkboxes = 0
                
                if hasattr(target_page, 'get') and target_page.get('/Annots'):
                    annotations = target_page['/Annots']
                    for annot_ref in annotations:
                        try:
                            if hasattr(annot_ref, 'get_object'):
                                annot = annot_ref.get_object()
                            else:
                                annot = annot_ref
                            
                            if not isinstance(annot, dict):
                                continue
                            
                            # Check if this is a widget annotation
                            if annot.get('/Subtype') != '/Widget':
                                continue
                            
                            # Get field name - could be short or fully qualified
                            field_name = annot.get('/T')
                            if not field_name:
                                continue
                            
                            # Extract short name (last part after dot)
                            short_name = str(field_name).split('.')[-1] if '.' in str(field_name) else str(field_name)
                            
                            # Check if this field needs updating
                            if short_name in checkbox_updates:
                                should_check = checkbox_updates[short_name]
                                
                                # Determine the actual export value from appearance dictionary
                                export_value = None
                                ap = annot.get('/AP')
                                if ap:
                                    if hasattr(ap, 'get_object'):
                                        ap = ap.get_object()
                                    if isinstance(ap, dict):
                                        n = ap.get('/N')  # Normal appearance
                                        if n:
                                            if hasattr(n, 'get_object'):
                                                n = n.get_object()
                                            if isinstance(n, dict):
                                                # Get all keys except /Off
                                                keys = [k for k in n.keys() if str(k) != '/Off']
                                                if keys:
                                                    # Use the first non-/Off key as export value
                                                    export_value = keys[0]
                                
                                # Fallback to common values if appearance dict doesn't have info
                                if export_value is None:
                                    if should_check:
                                        # Try common checked values
                                        export_value = NameObject("/Yes")
                                    else:
                                        export_value = NameObject("/Off")
                                else:
                                    # Convert to NameObject if it's a string
                                    if isinstance(export_value, str):
                                        export_value = NameObject(export_value)
                                    elif not isinstance(export_value, NameObject):
                                        export_value = NameObject(str(export_value))
                                
                                # Set the value based on should_check
                                if should_check:
                                    annot[NameObject("/V")] = export_value
                                    annot[NameObject("/AS")] = export_value
                                else:
                                    annot[NameObject("/V")] = NameObject("/Off")
                                    annot[NameObject("/AS")] = NameObject("/Off")
                                
                                updated_checkboxes += 1
                                logger.debug(f"Updated checkbox annotation: {short_name} = {export_value if should_check else '/Off'}")
                        except Exception as e:
                            logger.debug(f"Error updating checkbox annotation: {e}")
                            continue
                
                if updated_checkboxes > 0:
                    logger.info(f"Updated {updated_checkboxes} checkbox annotations with /V and /AS")
            
            # Also update AcroForm directly to ensure checkbox values persist
            all_fields = reader.get_fields() if hasattr(reader, 'get_fields') else {}
            if all_fields:
                # Get writer's root to update AcroForm
                writer_root = None
                if hasattr(writer, '_root_object'):
                    writer_root = writer._root_object
                elif hasattr(writer, '_root'):
                    writer_root = writer._root
                
                if writer_root and isinstance(writer_root, dict) and '/AcroForm' in writer_root:
                    acroform_ref = writer_root['/AcroForm']
                    if hasattr(acroform_ref, 'get_object'):
                        acroform = acroform_ref.get_object()
                    else:
                        acroform = acroform_ref
                    
                    if acroform and isinstance(acroform, dict) and '/Fields' in acroform:
                        fields_array = acroform['/Fields']
                        updated_count = 0
                        
                        # Helper function to get export value for a checkbox field
                        def get_checkbox_export_value(field_obj):
                            """Get the export value for a checkbox from its appearance dictionary"""
                            try:
                                # Check for /AP (appearance) dictionary
                                ap = field_obj.get('/AP')
                                if ap:
                                    if hasattr(ap, 'get_object'):
                                        ap = ap.get_object()
                                    if isinstance(ap, dict):
                                        n = ap.get('/N')  # Normal appearance
                                        if n:
                                            if hasattr(n, 'get_object'):
                                                n = n.get_object()
                                            if isinstance(n, dict):
                                                # Get all keys except /Off
                                                keys = [k for k in n.keys() if str(k) != '/Off']
                                                if keys:
                                                    return keys[0]
                            except:
                                pass
                            return None
                        
                        # Helper function to recursively find fields
                        def update_field_recursive(field_obj, target_short_name, value):
                            """Recursively search for field and update it"""
                            if not isinstance(field_obj, dict):
                                return False
                            
                            field_name = field_obj.get('/T')
                            if field_name:
                                # Check if this field matches (by short name or full name)
                                short_field_name = str(field_name).split('.')[-1] if '.' in str(field_name) else str(field_name)
                                if short_field_name == target_short_name or str(field_name) == target_short_name:
                                    # For checkboxes (boolean values), determine export value
                                    if isinstance(value, bool):
                                        export_value = get_checkbox_export_value(field_obj)
                                        if export_value is None:
                                            # Fallback to /Yes or /Off
                                            export_value = NameObject("/Yes") if value else NameObject("/Off")
                                        else:
                                            # Convert to NameObject
                                            if not isinstance(export_value, NameObject):
                                                export_value = NameObject(str(export_value))
                                        
                                        if value:
                                            field_obj[NameObject("/V")] = export_value
                                            field_obj[NameObject("/AS")] = export_value
                                        else:
                                            field_obj[NameObject("/V")] = NameObject("/Off")
                                            field_obj[NameObject("/AS")] = NameObject("/Off")
                                    else:
                                        # Text field or other
                                        field_obj[NameObject("/V")] = value
                                    return True
                            
                            # Check kids (for nested fields)
                            if '/Kids' in field_obj:
                                for kid_ref in field_obj['/Kids']:
                                    try:
                                        if hasattr(kid_ref, 'get_object'):
                                            kid = kid_ref.get_object()
                                        else:
                                            kid = kid_ref
                                        if update_field_recursive(kid, target_short_name, value):
                                            return True
                                    except:
                                        continue
                            
                            return False
                        
                        # Update each field in converted_field_values
                        for short_name, field_value in converted_field_values.items():
                            found = False
                            for field_ref in fields_array:
                                try:
                                    if hasattr(field_ref, 'get_object'):
                                        field = field_ref.get_object()
                                    else:
                                        field = field_ref
                                    
                                    if update_field_recursive(field, short_name, field_value):
                                        updated_count += 1
                                        found = True
                                        logger.debug(f"Updated AcroForm field: {short_name} = {field_value}")
                                        break
                                except Exception as e:
                                    logger.debug(f"Error updating field {short_name} in AcroForm: {e}")
                                    continue
                            
                            if not found:
                                logger.debug(f"Could not find field {short_name} in AcroForm structure")
                        
                        if updated_count > 0:
                            logger.info(f"Updated {updated_count} fields directly in AcroForm")
        except Exception as e:
            logger.warning(f"Could not update checkboxes directly: {e}")
        
        # Now fill fields using update_page_form_field_values
        # This will handle text fields and may also update checkboxes
        # Use auto_regenerate=True to ensure appearance streams are updated
        if page_number is not None:
            logger.info(f"Filling fields on page {page_number}")
            # Convert boolean values back to appropriate format for update_page_form_field_values
            # For checkboxes, we've already set /V and /AS above, so this is mainly for text fields
            field_values_for_update = {name: val for name, val in converted_field_values.items() if not isinstance(val, bool)}
            
            if field_values_for_update:
                writer.update_page_form_field_values(
                    writer.pages[page_number],
                    field_values_for_update,
                    auto_regenerate=True  # Regenerate appearances so checkboxes are visible
                )
        else:
            # Fill all pages
            logger.info("Filling fields on all pages")
            field_values_for_update = {name: val for name, val in converted_field_values.items() if not isinstance(val, bool)}
            if field_values_for_update:
                for page in writer.pages:
                    writer.update_page_form_field_values(
                        page,
                        field_values_for_update,
                        auto_regenerate=True  # Regenerate appearances so checkboxes are visible
                    )
        
        # Ensure output directory exists
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        
        # Write to file
        with open(output_path, "wb") as output_file:
            writer.write(output_file)
        
        logger.info(f"Successfully saved filled PDF to {output_path}")
        return output_path
