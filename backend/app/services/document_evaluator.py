"""
Document evaluator service
Scores Document B against Document A's requirements using DSPy-optimized chains
"""
import logging
from typing import List, Dict, Tuple, Optional
import dspy
from app.services.rag_service import get_dspy_lm
from app.services.criteria_extractor import extract_criteria_from_document
from app.services.pinecone_service import search as pinecone_search, get_namespace
from app.models import DocumentChunk

logger = logging.getLogger(__name__)


def parse_score_string(score_input) -> float:
    """
    Parse score from various string formats:
    - Fractions: '4 / 5' -> 80.0 (4/5 * 100)
    - Percentages: '80%' -> 80.0
    - Numeric strings: '80' -> 80.0
    - Already numeric: 80 -> 80.0
    """
    if isinstance(score_input, (int, float)):
        return float(score_input)
    
    score_str = str(score_input).strip()
    
    # Try to parse fraction format (e.g., "4 / 5", "4/5", "3/4")
    import re
    fraction_match = re.search(r'(\d+)\s*/\s*(\d+)', score_str)
    if fraction_match:
        numerator = float(fraction_match.group(1))
        denominator = float(fraction_match.group(2))
        if denominator > 0:
            # Convert fraction to 0-100 scale
            return (numerator / denominator) * 100.0
    
    # Try to parse percentage format (e.g., "80%", "80 %")
    percentage_match = re.search(r'(\d+(?:\.\d+)?)\s*%', score_str)
    if percentage_match:
        return float(percentage_match.group(1))
    
    # Try to extract any numeric value
    numeric_match = re.search(r'(\d+(?:\.\d+)?)', score_str)
    if numeric_match:
        return float(numeric_match.group(1))
    
    # Fallback: try direct conversion
    try:
        return float(score_str)
    except ValueError:
        raise ValueError(f"Could not parse score string: {score_str}. Score must be a valid number, percentage, or fraction.")


class DocumentScorer(dspy.Module):
    """DSPy module to score Document B per criterion
    
    Uses DSPy 3.0.4 Predict for more direct structured output.
    Predict is more direct than ChainOfThought and may produce better structured outputs.
    """
    
    def __init__(self):
        super().__init__()
        # Use Predict instead of ChainOfThought for more direct structured output
        # Predict is better for structured outputs where we need specific formats
        self.score = dspy.Predict(
            "document_a_full_context, document_a_needs, document_b_content, criterion -> score, explanation, highlights"
        )
    
    def forward(
        self,
        document_a_full_context: str,
        document_a_needs: str,
        document_b_content: str,
        criterion: Dict
    ) -> Dict:
        """
        Score Document B content against a specific criterion
        
        Args:
            document_a_full_context: Relevant sections from Document A with full requirements context
            document_a_needs: Extracted service needs from Document A (summary)
            document_b_content: Relevant content from Document B
            criterion: Criterion dict with name, description, weight
            
        Returns:
            Dict with score (0-100), explanation, and highlights
        """
        criterion_name = criterion.get("name", "Unknown")
        criterion_desc = criterion.get("description", "")
        
        prompt = f"""Evaluate how well the service offerings (Document B) meet the requirements (Document A) for the criterion: {criterion_name}

🚨🚨🚨 ABSOLUTE REQUIREMENT - READ THIS FIRST 🚨🚨🚨
The "score" field MUST be a NUMBER (80, 85.5, 67), NEVER a fraction string ("4/5", "3/4").
If you think "4 out of 5 requirements met", you MUST convert it to 80 (NOT "4/5").
Fraction strings like "4/5" or "4 / 5" are FORBIDDEN and will cause errors.
ONLY return numeric scores: 0, 1, 2, ... 100, or decimals like 85.5, 67.3

Criterion: {criterion_name}
Description: {criterion_desc}

FULL REQUIREMENTS CONTEXT FROM DOCUMENT A:
{document_a_full_context}

EXTRACTED SERVICE NEEDS (Summary):
{document_a_needs}

SERVICE OFFERINGS FROM DOCUMENT B:
{document_b_content}

CRITICAL SCORING METHODOLOGY:
You MUST calculate the score based on ACTUAL ANALYSIS of how well Document B meets Document A's requirements. The score is NOT arbitrary - it must reflect the actual percentage of requirements met.

SCORING PROCESS (follow this exactly):
1. Identify ALL specific requirements from Document A related to this criterion
2. Check each requirement against Document B to see if it's met, partially met, or not met
3. Calculate: (requirements_fully_met / total_requirements) * 100
4. Adjust for partial matches: If a requirement is partially met, count it as 0.5
5. Apply severity weighting: Major gaps reduce score more than minor gaps
6. The final score MUST reflect this calculation, not a random number

SCORE GUIDELINES (use these ranges based on ACTUAL analysis):
- 0-30: Less than 30% of requirements met, major gaps or contradictions
- 31-60: 30-60% of requirements met, significant gaps remain
- 61-79: 60-79% of requirements met, most requirements satisfied with minor gaps
- 80-100: 80-100% of requirements met, excellent alignment

IMPORTANT SCORING RULES:
- DO NOT default to 80 or any specific number
- DO NOT use round numbers (like 50, 60, 70, 80) unless they accurately reflect the analysis
- DO calculate the score based on actual requirements coverage
- DO use precise scores (e.g., 73, 67, 84) that reflect the actual match percentage
- DO provide evidence in the explanation that supports your calculated score
- CRITICAL: Return score as a NUMBER (e.g., 67, 73, 85), NOT as a fraction string (NOT "4/5" or "3/4")
- The score field must be numeric: 67, 73.5, 85, 92.3 - NOT "4/5", "3/4", or any fraction format

REQUIRED OUTPUT FORMAT:
You MUST respond with ONLY a valid JSON object. No markdown, no code blocks, no text before or after.

{{
  "score": <NUMBER 0-100, NOT a fraction string. Examples: 80, 85.5, 67.3, 92>,
  "explanation": "<detailed explanation showing: (1) how you calculated the score, (2) which requirements are met/not met, (3) specific evidence from both documents supporting the score>",
  "highlights": {{
    "matches": ["<specific requirement from Document A that Document B meets>", ...],
    "mismatches": ["<specific requirement from Document A that Document B contradicts or doesn't meet>", ...],
    "gaps": ["<specific requirement from Document A that is missing from Document B>", ...]
  }}
}}

⚠️ REMINDER: "score" must be a NUMBER like 80 or 85.5, NOT a fraction string like "4/5". Fraction strings will cause your response to be REJECTED.

EXAMPLE (for reference):
If Document A requires: "24/7 support, security compliance, cost under $100k"
And Document B provides: "24/7 support, security compliance, but cost is $120k"
Then score should be approximately 67 (2 out of 3 requirements fully met = 66.7%)

{{
  "score": 67,
  "explanation": "Document B meets 2 of 3 key requirements: provides 24/7 support and security compliance as required. However, cost exceeds the $100k budget by $20k, representing a 33% overage. Score calculated as: (2 fully met + 0 partial) / 3 total = 66.7%, rounded to 67.",
  "highlights": {{
    "matches": ["Provides 24/7 support as required", "Meets security compliance standards"],
    "mismatches": ["Cost is $120k, exceeding $100k budget by 20%"],
    "gaps": []
  }}
}}

NOTE: In the JSON above, "score" is a NUMBER (67), NOT a fraction string like "4/5" or "2/3". Always return numeric scores.

CRITICAL: In the JSON example above, notice that "score" is a NUMBER (67), NOT a fraction string like "4/5" or "2/3". 
You MUST return the score as a numeric value (integer or decimal), never as a fraction string.
Examples of CORRECT scores: 67, 73, 85.5, 92.3
Examples of INCORRECT scores: "4/5", "3/4", "2/3" (these are WRONG - do not use fractions)

REMEMBER: Your score MUST be based on actual requirements analysis, not arbitrary numbers. Show your calculation in the explanation."""
        
        try:
            # Log what we're sending to DSPy
            logger.info(f"=== SCORING REQUEST for {criterion_name} ===")
            logger.info(f"Document A context length: {len(document_a_full_context)}")
            logger.info(f"Document A needs length: {len(document_a_needs)}")
            logger.info(f"Document B content length: {len(document_b_content)}")
            logger.info(f"Prompt length: {len(prompt)}")
            
            prediction = self.score(
                document_a_full_context=document_a_full_context,
                document_a_needs=document_a_needs,
                document_b_content=document_b_content,
                criterion=criterion_name
            )
            
            # Log what DSPy returned
            logger.info(f"=== DSPy PREDICTION for {criterion_name} ===")
            logger.info(f"Prediction type: {type(prediction)}")
            logger.info(f"Prediction attributes: {dir(prediction)}")
            if hasattr(prediction, 'reasoning'):
                logger.info(f"Prediction reasoning: {prediction.reasoning}")
            logger.info(f"Full prediction object: {prediction}")
            
            # Extract results from prediction
            # DSPy ChainOfThought returns prediction with reasoning and answer attributes
            import json
            
            # First, try to access fields directly (DSPy might return them as attributes)
            # Check all possible attribute names
            prediction_dict = {}
            if hasattr(prediction, '__dict__'):
                prediction_dict = prediction.__dict__
                logger.info(f"Prediction __dict__ for {criterion_name}: {prediction_dict}")
            
            # Try direct attribute access first
            if hasattr(prediction, 'score'):
                try:
                    raw_score = prediction.score
                    # Check if it's a fraction string - convert it but log a strong warning
                    if isinstance(raw_score, str) and ('/' in raw_score or ' / ' in raw_score):
                        logger.error(f"❌ AI returned fraction string '{raw_score}' for {criterion_name}. This violates the requirement for numeric scores. Converting to numeric but this should NOT happen.")
                        logger.error(f"   The AI was explicitly instructed to return numeric scores, not fractions. This indicates the prompt may need adjustment.")
                        # Convert the fraction to numeric (e.g., "4/5" -> 80.0)
                        score = parse_score_string(raw_score)
                        logger.warning(f"   Converted '{raw_score}' to {score}, but future responses should return numeric scores directly.")
                    else:
                        score = parse_score_string(raw_score)
                    
                    explanation = getattr(prediction, 'explanation', '')
                    highlights = getattr(prediction, 'highlights', {})
                    logger.info(f"Got direct structured response for {criterion_name}: raw_score={raw_score}, parsed_score={score}")
                    
                    # Validate and return
                    score = max(0, min(100, score))
                    if not isinstance(highlights, dict):
                        highlights = {}
                    if "matches" not in highlights:
                        highlights["matches"] = []
                    if "mismatches" not in highlights:
                        highlights["mismatches"] = []
                    if "gaps" not in highlights:
                        highlights["gaps"] = []
                    return {
                        "score": score,
                        "explanation": str(explanation) if explanation else f"Scored {score}/100 for {criterion_name}",
                        "highlights": highlights
                    }
                except Exception as e:
                    logger.warning(f"Failed to use direct attributes for {criterion_name}: {e}")
            
            # Try to parse the response
            response_text = ""
            if hasattr(prediction, 'answer'):
                response_text = str(prediction.answer)
                logger.info(f"Got response from prediction.answer for {criterion_name}, length: {len(response_text)}")
            else:
                response_text = str(prediction)
                logger.info(f"Got response as string for {criterion_name}, length: {len(response_text)}")
            
            # Log FULL response for debugging (this is critical!)
            logger.info(f"=== FULL AI RESPONSE for {criterion_name} ===")
            logger.info(f"Response length: {len(response_text)}")
            logger.info(f"Full response: {response_text}")
            logger.info(f"=== END AI RESPONSE ===")
            
            # Parse from string response
            try:
                json_start = response_text.find('{')
                json_end = response_text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    json_str = response_text[json_start:json_end]
                    logger.info(f"Extracted JSON string for {criterion_name}: {json_str[:500]}")
                    parsed = json.loads(json_str)
                    if "score" not in parsed:
                        raise ValueError(f"No 'score' field found in AI response JSON for {criterion_name}. Full response: {response_text[:500]}")
                    raw_score = parsed.get("score")
                    logger.info(f"Raw score from JSON for {criterion_name}: {raw_score} (type: {type(raw_score)})")
                    
                    # Reject fraction strings - force numeric format
                    if isinstance(raw_score, str) and ('/' in raw_score or ' / ' in raw_score):
                        logger.error(f"❌ AI returned fraction string '{raw_score}' in JSON for {criterion_name}. This violates the requirement for numeric scores. Rejecting response.")
                        raise ValueError(f"AI returned fraction string '{raw_score}' instead of numeric score. The score field must be a NUMBER (e.g., 80, 85.5), NOT a fraction string like '4/5' or '3/4'.")
                    
                    score = parse_score_string(raw_score)
                    logger.info(f"Parsed JSON for {criterion_name}: raw_score={raw_score} -> parsed_score={score}")
                    explanation = parsed.get("explanation", "")
                    highlights = parsed.get("highlights", {})
                    
                    # Handle case where highlights might be a string or need parsing
                    if isinstance(highlights, str):
                        # Try to parse highlights if it's a JSON string
                        try:
                            highlights = json.loads(highlights)
                        except (json.JSONDecodeError, ValueError):
                            highlights = {}
                    
                    # Ensure highlights has the right structure
                    if not isinstance(highlights, dict):
                        highlights = {}
                    
                    # Validate arrays exist and are lists
                    for key in ["matches", "mismatches", "gaps"]:
                        if key not in highlights:
                            highlights[key] = []
                        elif not isinstance(highlights[key], list):
                            # If it's a string, try to split it
                            if isinstance(highlights[key], str):
                                highlights[key] = [h.strip() for h in highlights[key].split('\n') if h.strip()]
                            else:
                                highlights[key] = []
                    
                    # Log if highlights are missing or empty for debugging
                    if not highlights or not any(highlights.values()):
                        logger.debug(f"Highlights missing or empty in AI response for {criterion_name}. Parsed JSON keys: {list(parsed.keys())}. Full response preview: {response_text[:500]}")
                else:
                    # Fallback parsing
                    logger.warning(f"No JSON found in response for {criterion_name}, using fallback parser")
                    logger.info(f"Response text for fallback parsing: {response_text}")
                    score, explanation, highlights = self._fallback_parse(response_text)
                    logger.info(f"Fallback parser returned score: {score} for {criterion_name}")
            except (json.JSONDecodeError, ValueError) as e:
                logger.warning(f"JSON parsing failed for {criterion_name}: {e}")
                logger.info(f"Response text that failed to parse: {response_text}")
                score, explanation, highlights = self._fallback_parse(response_text)
                logger.info(f"Fallback parser returned score: {score} for {criterion_name}")
            
            # Validate score is in range
            final_score = max(0, min(100, parse_score_string(score)))
            if final_score != score:
                logger.debug(f"Score adjusted for {criterion_name}: {score} -> {final_score}")
            score = final_score
            
            # Log final score for debugging
            logger.info(f"=== FINAL SCORE for {criterion_name}: {score}/100 ===")
            if score == 80.0:
                logger.warning(f"⚠️ WARNING: Score is exactly 80.0 for {criterion_name} - this might indicate a parsing issue!")
                logger.warning(f"Response text that led to this score: {response_text[:1000]}")
            
            # Ensure highlights structure
            if not isinstance(highlights, dict):
                highlights = {}
            if "matches" not in highlights:
                highlights["matches"] = []
            if "mismatches" not in highlights:
                highlights["mismatches"] = []
            if "gaps" not in highlights:
                highlights["gaps"] = []
            
            # Log highlights status for debugging
            total_highlights = len(highlights.get("matches", [])) + len(highlights.get("mismatches", [])) + len(highlights.get("gaps", []))
            if total_highlights == 0:
                logger.debug(f"No highlights extracted for criterion {criterion_name}. This may indicate the AI didn't return highlights in the expected format.")
            else:
                logger.debug(f"Extracted {total_highlights} highlights for criterion {criterion_name}: {len(highlights.get('matches', []))} matches, {len(highlights.get('mismatches', []))} mismatches, {len(highlights.get('gaps', []))} gaps")
            
            return {
                "score": score,
                "explanation": str(explanation) if explanation else f"Scored {score}/100 for {criterion_name}",
                "highlights": highlights
            }
            
        except Exception as e:
            logger.error(f"Error scoring criterion {criterion_name}: {e}", exc_info=True)
            # Re-raise the error - no default scores allowed
            raise ValueError(f"Failed to extract score for criterion '{criterion_name}': {str(e)}")
    
    def _fallback_parse(self, text: str) -> Tuple[float, str, Dict]:
        """Fallback parsing when JSON extraction fails"""
        # Try to extract score from text - be smarter about finding the actual score
        import re
        score = None  # No default - must extract from text
        
        # First, try to find score near keywords like "score:", "rating:", "evaluation:"
        score_patterns = [
            r'"score"\s*:\s*(\d{1,3})',  # JSON format: "score": 75
            r'score["\']?\s*[:=]\s*(\d{1,3})',  # score: 75 or score=75
            r'rating["\']?\s*[:=]\s*(\d{1,3})',  # rating: 75
            r'evaluation["\']?\s*[:=]\s*(\d{1,3})',  # evaluation: 75
            r'scored?\s+(\d{1,3})\s*(?:out of|\/|/)\s*100',  # scored 75 out of 100
            r'score\s+of\s+(\d{1,3})',  # score of 75
            r'(\d{1,2})/100',  # 75/100 format
        ]
        
        for pattern in score_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                potential_score = float(match.group(1))
                if 0 <= potential_score <= 100:
                    score = potential_score
                    logger.debug(f"Extracted score {score} using pattern: {pattern}")
                    break
        
        # If no score found near keywords, look for numbers but avoid ranges and prompt text
        if score is None:
            # Avoid extracting from ranges like "61-80" or prompt text
            # Look for standalone numbers that are likely scores
            # Skip numbers in ranges (X-Y format) and very small numbers (< 10)
            standalone_numbers = re.findall(r'\b([6-9]\d|100)\b', text)
            if standalone_numbers:
                # Take the first reasonable score candidate
                potential_scores = [float(n) for n in standalone_numbers if 60 <= float(n) <= 100]
                if potential_scores:
                    score = potential_scores[0]
                    logger.debug(f"Extracted score {score} from standalone numbers")
                else:
                    # Last resort: find any number between 0-100, but avoid ranges
                    all_numbers = re.findall(r'\b(\d{1,3})\b', text)
                    # Filter out numbers that are part of ranges (X-Y) or very small
                    for num_str in all_numbers:
                        num = float(num_str)
                        if 0 <= num <= 100 and num >= 10:  # Avoid single digits
                            # Check if it's not part of a range
                            num_pos = text.find(num_str)
                            if num_pos > 0 and num_pos < len(text) - len(num_str):
                                before = text[max(0, num_pos-5):num_pos]
                                after = text[num_pos+len(num_str):min(len(text), num_pos+len(num_str)+5)]
                                # Skip if it looks like part of a range (X-Y or X/Y)
                                if not re.search(r'[-/]', before + after):
                                    score = num
                                    logger.debug(f"Extracted score {score} as fallback")
                                    break
        
        # If we still don't have a score, raise an error - no hardcoded defaults allowed
        if score is None:
            raise ValueError(f"Could not extract score from AI response. Response text: {text[:1000]}")
        
        score = max(0, min(100, score))
        
        explanation = text[:500] if len(text) > 500 else text
        
        # Try to extract highlights from text even in fallback mode
        highlights = {
            "matches": [],
            "mismatches": [],
            "gaps": []
        }
        
        # Look for matches/mismatches/gaps in the text
        text_lower = text.lower()
        
        # Try to find matches section
        matches_patterns = [
            r'matches?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'meets?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'aligns?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)'
        ]
        for pattern in matches_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            if matches:
                highlights["matches"] = [m.strip() for m in matches[:5]]  # Limit to 5
                break
        
        # Try to find mismatches section
        mismatch_patterns = [
            r'mismatches?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'doesn\'?t meet[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'not meet[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)'
        ]
        for pattern in mismatch_patterns:
            mismatches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            if mismatches:
                highlights["mismatches"] = [m.strip() for m in mismatches[:5]]
                break
        
        # Try to find gaps section
        gaps_patterns = [
            r'gaps?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'missing[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)',
            r'lacks?[:\-]?\s*(.+?)(?:\n\n|\n(?=[A-Z])|$)'
        ]
        for pattern in gaps_patterns:
            gaps = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            if gaps:
                highlights["gaps"] = [g.strip() for g in gaps[:5]]
                break
        
        return score, explanation, highlights


async def evaluate_documents(
    doc_a_text: str,
    doc_a_chunks: List[Dict] = None,
    doc_b_text: str = None,
    doc_b_chunks: List[Dict] = None,
    user_id: str = "default_user",
    evaluation_id: str = "temp"
) -> Tuple[List[str], List[Dict], Dict[str, Dict]]:
    """
    Evaluate Document B against Document A's requirements
    
    Args:
        doc_a_text: Full text of Document A (requirements/criteria)
        doc_a_chunks: Optional chunks of Document A (for large documents)
        doc_b_text: Full text of Document B (service offerings)
        doc_b_chunks: List of Document B chunks with text and metadata
        user_id: User ID for namespace
        evaluation_id: Evaluation ID for namespace
        
    Returns:
        Tuple of (service_needs, evaluation_criteria, criterion_results)
        - service_needs: List of extracted service needs
        - evaluation_criteria: List of criterion dicts
        - criterion_results: Dict mapping criterion_name -> {score, explanation, highlights}
    """
    # Initialize DSPy
    get_dspy_lm()
    
    # Step 1: Extract criteria from Document A (handles chunking internally)
    logger.info("Extracting criteria from Document A")
    from app.services.criteria_extractor import extract_criteria_from_document
    service_needs, evaluation_criteria = await extract_criteria_from_document(
        doc_a_text, 
        chunks=doc_a_chunks  # Pass chunks if available
    )
    
    if not evaluation_criteria:
        logger.warning("No evaluation criteria extracted, using default")
        evaluation_criteria = [{
            "name": "Overall Match",
            "description": "Overall match between requirements and offerings",
            "weight": 1.0
        }]
    
    # Step 2: For each criterion, search both documents and score
    logger.info(f"Scoring Document B against {len(evaluation_criteria)} criteria")
    scorer = DocumentScorer()
    criterion_results = {}
    
    # Combine service needs for search context
    needs_text = "\n".join([f"- {need}" for need in service_needs])
    
    for criterion in evaluation_criteria:
        criterion_name = criterion.get("name", "Unknown")
        logger.info(f"Scoring criterion: {criterion_name}")
        
        # Build search query for finding relevant requirements from Document A
        doc_a_search_query = f"{criterion_name} {criterion.get('description', '')} requirements specifications"
        
        # Search Document A for relevant requirements sections
        doc_a_relevant_context = ""
        try:
            eval_namespace = f"eval_{evaluation_id}"
            # Search Document A chunks for requirements related to this criterion
            # Note: Pinecone filter may not work with document_type, so we'll search and filter results
            doc_a_search_results = await pinecone_search(
                user_id=user_id,
                kb_id=eval_namespace,
                query_text=doc_a_search_query,
                top_k=10,  # Get more results, then filter
                use_reranking=True,
                index_type="doc_evaluator"
            )
            
            if doc_a_search_results:
                # Filter to Document A chunks only (those with document_type: requirements or doc_a in ID)
                doc_a_contexts = []
                for result in doc_a_search_results:
                    content = result.get("content", "")
                    metadata = result.get("metadata", {})
                    result_id = result.get("id", "")
                    
                    # Check if this is a Document A chunk
                    if (metadata.get("document_type") == "requirements" or 
                        "doc_a" in result_id.lower() or
                        result_id.startswith(f"eval_{evaluation_id}_doc_a")):
                        if content:
                            doc_a_contexts.append(content)
                
                if doc_a_contexts:
                    # Take top 5 most relevant Document A sections
                    doc_a_relevant_context = "\n\n---\n\n".join(doc_a_contexts[:5])
                    logger.info(f"Found {len(doc_a_contexts)} relevant requirement sections from Document A for criterion {criterion_name}")
        except Exception as e:
            logger.warning(f"Failed to search Document A for criterion {criterion_name}: {e}")
        
        # Fallback: use Document A chunks or full text if search failed
        if not doc_a_relevant_context:
            if doc_a_chunks:
                # Use first few chunks that might be relevant
                doc_a_relevant_context = "\n\n---\n\n".join([
                    chunk.get("text", "")[:1000] 
                    for chunk in doc_a_chunks[:3] 
                    if chunk.get("text", "")
                ])
            else:
                # Use beginning of Document A (usually contains requirements overview)
                doc_a_relevant_context = doc_a_text[:3000]
        
        # Search Document B chunks relevant to this criterion using Pinecone
        # Use criterion name + description + service needs as search query
        search_query = f"{criterion_name} {criterion.get('description', '')} {needs_text[:200]}"
        
        # Try to use Pinecone semantic search first
        combined_content = ""
        try:
            # Search Pinecone for relevant chunks
            eval_namespace = f"eval_{evaluation_id}"
            search_results = await pinecone_search(
                user_id=user_id,
                kb_id=eval_namespace,
                query_text=search_query,
                top_k=10,  # Get top 10 most relevant chunks
                use_reranking=True,  # Use reranking for better results
                index_type="doc_evaluator"
            )
            
            if search_results:
                # Filter to Document B chunks only and combine top relevant chunks from Pinecone
                chunk_texts = []
                for result in search_results:
                    content = result.get("content", "")
                    metadata = result.get("metadata", {})
                    result_id = result.get("id", "")
                    
                    # Check if this is a Document B chunk (not Document A)
                    # Document B chunks have document_type="offerings" or don't have "doc_a" in ID
                    is_doc_b = False
                    if metadata.get("document_type") == "offerings":
                        is_doc_b = True
                    elif "doc_a" not in result_id.lower():
                        # Check if it's not a Document A chunk by ID pattern
                        if not result_id.startswith(f"eval_{evaluation_id}_doc_a"):
                            is_doc_b = True
                    
                    if content and is_doc_b:
                        chunk_texts.append(content)
                
                if chunk_texts:
                    combined_content = "\n\n---\n\n".join(chunk_texts)
                    logger.info(f"Found {len(chunk_texts)} relevant chunks from Pinecone for criterion {criterion_name}")
                else:
                    # Fallback to in-memory chunks
                    logger.warning(f"No content in Pinecone results, using in-memory chunks")
                    if doc_b_chunks:
                        chunk_texts = [chunk.get("text", "") for chunk in doc_b_chunks[:10]]
                        combined_content = "\n\n---\n\n".join(chunk_texts)
                    else:
                        combined_content = doc_b_text[:5000]
            else:
                # No Pinecone results, fallback to in-memory chunks
                logger.warning(f"No Pinecone results for criterion {criterion_name}, using in-memory chunks")
                if doc_b_chunks:
                    chunk_texts = [chunk.get("text", "") for chunk in doc_b_chunks[:10]]
                    combined_content = "\n\n---\n\n".join(chunk_texts)
                else:
                    combined_content = doc_b_text[:5000]
        except Exception as e:
            # Fallback to in-memory chunks if Pinecone search fails
            logger.warning(f"Pinecone search failed for criterion {criterion_name}: {e}. Using in-memory chunks.")
            if doc_b_chunks:
                chunk_texts = [chunk.get("text", "") for chunk in doc_b_chunks[:10]]
                combined_content = "\n\n---\n\n".join(chunk_texts)
            else:
                combined_content = doc_b_text[:5000]
        
        # Score using DSPy with full Document A context
        result = scorer(
            document_a_full_context=doc_a_relevant_context,
            document_a_needs=needs_text,
            document_b_content=combined_content,
            criterion=criterion
        )
        
        criterion_results[criterion_name] = result
        logger.info(f"Criterion {criterion_name} scored: {result['score']}/100")
    
    return service_needs, evaluation_criteria, criterion_results

