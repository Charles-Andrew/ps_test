# services/ai_analyzer.py

from openai import OpenAI
from typing import Dict, List
import json
import logging

logger = logging.getLogger(__name__)

class OpenAIFormAnalyzer:
    """Use OpenAI to analyze form fields and generate appropriate field values"""
    
    def __init__(self, api_key: str, model: str = "gpt-5-mini"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
    
    def analyze_and_fill(
        self,
        form_fields: Dict,
        context: str = ""
    ) -> Dict:
        """
        Analyze form fields and generate appropriate values
        
        Args:
            form_fields: Dict of field names and their properties
            context: Optional context about what to fill
        
        Returns:
            Dict mapping field names to generated values
        """
        
        # Build detailed field description, grouping checkboxes separately
        field_descriptions = []
        checkbox_fields = []
        text_fields = []
        
        for name, props in form_fields.items():
            field_type = props.get("type", "unknown")
            current_value = props.get("value", "")
            rect = props.get("rect", None)
            
            # Format field description with available information
            desc = f"- Field: {name}"
            desc += f"\n  Type: {field_type}"
            if current_value:
                desc += f"\n  Current value: {current_value}"
            if rect:
                desc += f"\n  Position: {rect}"
            
            # Group by type for better context
            if field_type == '/Btn':  # Checkbox/button
                checkbox_fields.append(desc)
            else:
                text_fields.append(desc)
        
        # Combine: text fields first, then checkboxes grouped together
        field_descriptions = text_fields + checkbox_fields
        
        system_prompt = """You are an AI assistant specialized in analyzing PDF form fields and generating appropriate field values.
Your task is to understand the form structure from the field metadata and generate realistic, appropriate values for each field based on:
- Field names (which often indicate what information is needed)
- Field types (text, checkbox, radio button, etc.)
- Any existing values
- The context provided by the user
- Logical relationships between fields (especially checkboxes)

Generate values that are:
- Realistic and appropriate for the field type
- Consistent with the form's purpose
- Properly formatted (dates, phone numbers, addresses, etc.)
- Logically consistent (especially for checkboxes - check them only when they make sense)"""

        # Build checkbox-specific instructions if we have checkboxes
        checkbox_instructions = ""
        if checkbox_fields:
            checkbox_instructions = f"""

IMPORTANT - CHECKBOX REASONING:
You will see {len(checkbox_fields)} checkbox fields below. For checkboxes, you MUST:
1. Analyze the checkbox field name to understand what it represents
2. Consider the form's purpose and context to determine if the checkbox should be checked
3. Check boxes only when they logically apply based on:
   - The field name meaning (e.g., "IF BRANCH OFFICE" should be checked only if it's a branch office)
   - The form context (e.g., if filling out a professional form, check relevant qualifications)
   - Relationships with other fields (e.g., if a text field indicates a branch office, check "IF BRANCH OFFICE")
4. Do NOT randomly check boxes - each checkbox should have a logical reason
5. If unsure, err on the side of leaving it unchecked (false) unless the field name clearly indicates it should be checked

Examples of good checkbox reasoning:
- "IF BRANCH OFFICE" checkbox: Check only if the firm/office being described is a branch office
- "Check if project performed with current firm": Check only if the project was actually done by the current firm
- Qualification checkboxes: Check only if the qualification actually applies
"""

        user_prompt = f"""Analyze the following PDF form fields and generate appropriate values for each field.

FORM FIELDS DETECTED:
{chr(10).join(field_descriptions)}

CONTEXT: {context if context else "Fill with sample/realistic data appropriate for the form type"}
{checkbox_instructions}

INSTRUCTIONS:
1. Analyze each field name to understand what information is needed
2. Generate realistic values that make sense for each field type:
   - Text fields: Provide appropriate text (names, addresses, descriptions, etc.)
   - Checkboxes: Provide boolean values (true/false) - but ONLY check (true) if it logically makes sense based on the field name and context
   - Radio buttons: Provide the selected option value
   - Date fields: Provide dates in appropriate format (YYYY-MM-DD or MM/DD/YYYY)
   - Number fields: Provide appropriate numeric values
3. Use the context provided to guide your value generation
4. For checkboxes specifically: Think about what the checkbox represents and whether it should be checked based on:
   - The meaning of the field name
   - The form's purpose and context
   - Relationships with other fields you're filling
   - Common form-filling logic
5. If a field should remain empty, omit it from the response
6. Ensure values are properly formatted and realistic
7. Be consistent - if you fill related fields, make sure checkbox states align with those values

Respond with ONLY a JSON object in this exact format:
{{
    "field_name_1": "value",
    "field_name_2": true,
    "field_name_3": "another value"
}}

Do not include any markdown formatting, explanation, or additional text. Only return the JSON object."""

        try:
            # Build request parameters
            # Note: Some newer models (like o1, o3, gpt-5) have different parameter requirements
            request_params = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                "response_format": {"type": "json_object"}
            }
            
            # Determine which parameters to use based on model type
            # GPT-5 and newer models (o-series) require max_completion_tokens and don't support custom temperature
            # Older models (GPT-3.5, GPT-4) use max_tokens and support temperature
            # Note: Reasoning models (GPT-5, o-series) use tokens for internal reasoning,
            # so we need to allocate more tokens to ensure output is generated
            model_lower = self.model.lower()
            if any(model_name in model_lower for model_name in ['gpt-5', 'o1', 'o3', 'o4']):
                # Newer models require max_completion_tokens
                # These models don't support custom temperature (only default value 1)
                # Allocate more tokens since reasoning tokens count toward the limit
                # Start with 8000 to allow for both reasoning and output generation
                request_params["max_completion_tokens"] = 8000
            else:
                # Older models use max_tokens and support temperature
                request_params["max_tokens"] = 2000
                request_params["temperature"] = 0.7
            
            # Try the request, with fallback handling for edge cases
            try:
                response = self.client.chat.completions.create(**request_params)
            except Exception as e:
                error_str = str(e).lower()
                error_type = type(e).__name__
                
                # Handle BadRequestError: if temperature is not supported, remove it and retry
                if error_type == "BadRequestError" and "temperature" in error_str and ("not support" in error_str or "unsupported value" in error_str):
                    request_params.pop("temperature", None)
                    response = self.client.chat.completions.create(**request_params)
                # Handle BadRequestError: if max_completion_tokens is not supported, try max_tokens
                elif error_type == "BadRequestError" and "max_completion_tokens" in error_str and "not supported" in error_str:
                    request_params.pop("max_completion_tokens", None)
                    request_params["max_tokens"] = 2000
                    response = self.client.chat.completions.create(**request_params)
                # Handle BadRequestError: if max_tokens is not supported, try max_completion_tokens
                elif error_type == "BadRequestError" and "max_tokens" in error_str and ("not supported" in error_str or "use 'max_completion_tokens'" in error_str):
                    request_params.pop("max_tokens", None)
                    request_params["max_completion_tokens"] = 2000
                    response = self.client.chat.completions.create(**request_params)
                # Handle TypeError: if max_completion_tokens is not recognized by client, try max_tokens
                elif error_type == "TypeError" and "max_completion_tokens" in error_str and "unexpected keyword argument" in error_str:
                    request_params.pop("max_completion_tokens", None)
                    request_params["max_tokens"] = 2000
                    response = self.client.chat.completions.create(**request_params)
                else:
                    # Re-raise if it's a different error
                    raise
            
            # Parse response - log full response for debugging
            logger.debug(f"OpenAI API response: {response}")
            logger.debug(f"Response choices count: {len(response.choices)}")
            
            if not response.choices:
                logger.error("OpenAI response has no choices")
                raise ValueError("OpenAI API returned no response choices")
            
            choice = response.choices[0]
            message = choice.message
            finish_reason = choice.finish_reason
            
            logger.debug(f"Finish reason: {finish_reason}")
            logger.debug(f"Usage: {response.usage}")
            logger.debug(f"Message object: {message}")
            logger.debug(f"Message content type: {type(message.content)}")
            logger.debug(f"Message content: {repr(message.content)}")
            
            # Check if response was cut off due to length
            if finish_reason == 'length':
                logger.warning(f"Response was cut off due to length limit. Usage: {response.usage}")
                # If we have reasoning tokens but no output, the limit was too low
                if hasattr(response.usage, 'completion_tokens_details'):
                    details = response.usage.completion_tokens_details
                    if hasattr(details, 'reasoning_tokens') and hasattr(details, 'accepted_prediction_tokens'):
                        if details.reasoning_tokens > 0 and details.accepted_prediction_tokens == 0:
                            logger.error("All completion tokens were used for reasoning, none left for output")
                            raise ValueError("Token limit too low - all tokens used for reasoning, increase max_completion_tokens")
            
            # Check if content exists and is not None
            if message.content is None:
                logger.error("OpenAI response message content is None")
                logger.error(f"Full response object: {response}")
                raise ValueError("OpenAI API returned empty content")
            
            result_text = message.content.strip()
            logger.debug(f"Raw result text (length {len(result_text)}): {repr(result_text[:500])}")  # Log first 500 chars
            
            # Check if result_text is empty
            if not result_text:
                logger.error("OpenAI response content is empty after stripping")
                logger.error(f"Finish reason: {finish_reason}")
                logger.error(f"Usage: {response.usage}")
                logger.error(f"Full response object: {response}")
                raise ValueError("OpenAI API returned empty content - may need to increase max_completion_tokens")
            
            # Extract JSON from response (handle markdown code blocks if present)
            original_text = result_text
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0].strip()
                logger.debug(f"Extracted JSON from markdown code block")
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0].strip()
                logger.debug(f"Extracted JSON from code block")
            
            logger.debug(f"Final JSON text to parse (length {len(result_text)}): {repr(result_text[:500])}")
            
            # Parse JSON
            try:
                filled_values = json.loads(result_text)
            except json.JSONDecodeError as json_err:
                logger.error(f"JSON decode error. Original text: {repr(original_text[:1000])}")
                logger.error(f"Extracted text: {repr(result_text[:1000])}")
                logger.error(f"JSON error details: {json_err}")
                raise
            
            logger.info(f"Successfully analyzed form, generated {len(filled_values)} field values")
            return filled_values
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from OpenAI response: {e}")
            logger.error(f"Response was: {result_text}")
            raise ValueError(f"Invalid JSON response from OpenAI: {e}")
        
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise

