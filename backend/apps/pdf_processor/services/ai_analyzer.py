# services/ai_analyzer.py

from openai import OpenAI
from typing import Dict, List
import json
import logging

logger = logging.getLogger(__name__)

class OpenAIFormAnalyzer:
    """Use OpenAI GPT-4o Vision to analyze form and generate field values"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    def analyze_and_fill(
        self,
        page_image_base64: str,
        form_fields: Dict,
        context: str = ""
    ) -> Dict:
        """
        Analyze page and generate appropriate values for form fields
        
        Args:
            page_image_base64: Base64 encoded page image
            form_fields: Dict of field names and their properties
            context: Optional context about what to fill
        
        Returns:
            Dict mapping field names to generated values
        """
        
        # Build field description
        field_descriptions = []
        for name, props in form_fields.items():
            field_type = props.get("type", "unknown")
            current_value = props.get("value", "empty")
            field_descriptions.append(
                f"- {name} (type: {field_type}, current: {current_value})"
            )
        
        system_prompt = """You are an AI assistant specialized in analyzing PDF forms and generating appropriate field values.
Your task is to understand the form structure from the image and generate realistic, appropriate values for each field."""

        user_prompt = f"""Analyze this PDF form page and generate appropriate values for the detected fields.

FORM FIELDS DETECTED:
{chr(10).join(field_descriptions)}

CONTEXT: {context if context else "Fill with sample/realistic data appropriate for the form type"}

INSTRUCTIONS:
1. Look at the form layout and understand what type of form this is
2. Generate realistic values that make sense for each field type
3. For text fields, provide appropriate text (names, addresses, etc.)
4. For checkboxes/radio buttons, provide boolean values (true/false)
5. Only fill fields that are visible and relevant on this specific page
6. If a field should remain empty, omit it from the response

Respond with ONLY a JSON object in this exact format:
{{
    "field_name_1": "value",
    "field_name_2": true,
    "field_name_3": "another value"
}}

Do not include any markdown formatting, explanation, or additional text."""

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",  # GPT-4o with vision
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": user_prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{page_image_base64}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2000,
                temperature=0.7
            )
            
            # Parse response
            result_text = response.choices[0].message.content.strip()
            
            # Extract JSON from response (handle markdown code blocks)
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0].strip()
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0].strip()
            
            # Parse JSON
            filled_values = json.loads(result_text)
            
            logger.info(f"Successfully analyzed form, generated {len(filled_values)} field values")
            return filled_values
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from OpenAI response: {e}")
            logger.error(f"Response was: {result_text}")
            raise ValueError(f"Invalid JSON response from OpenAI: {e}")
        
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise

