"""
Criteria extraction service using DSPy
Extracts service needs and evaluation metrics from Document A (requirements/criteria)
Supports both full-text and chunked extraction for large documents
"""
import logging
import json
from typing import List, Dict, Tuple, Optional
import asyncio
import dspy
from app.services.rag_service import get_dspy_lm
from app.services.chunking_service import get_token_count

logger = logging.getLogger(__name__)

# Token limit for single extraction (GPT-5-mini context window consideration)
MAX_EXTRACTION_TOKENS = 8000  # Conservative limit to leave room for prompt and response


class CriteriaExtractor(dspy.Module):
    """DSPy module to extract service needs and evaluation criteria from document"""
    
    def __init__(self):
        super().__init__()
        # Chain of Thought signature for extracting criteria
        self.extract = dspy.ChainOfThought(
            "document_text -> service_needs, evaluation_criteria"
        )
    
    def __call__(self, document_text: str) -> Tuple[List[str], List[Dict]]:
        """
        Extract service needs and evaluation criteria from document text (called via __call__ instead of forward)
        
        Args:
            document_text: Full text of Document A (requirements/criteria)
            
        Returns:
            Tuple of (service_needs, evaluation_criteria)
            - service_needs: List of service requirements/needs
            - evaluation_criteria: List of dicts with name, description, weight
        """
        return self.forward(document_text)
    
    def forward(self, document_text: str) -> Tuple[List[str], List[Dict]]:
        """
        Extract service needs and evaluation criteria from document text
        
        Args:
            document_text: Full text of Document A (requirements/criteria)
            
        Returns:
            Tuple of (service_needs, evaluation_criteria)
            - service_needs: List of service requirements/needs
            - evaluation_criteria: List of dicts with name, description, weight
        """
        # Build prompt for extraction
        prompt = f"""Analyze the following document which contains requirements and evaluation criteria.

Document Text:
{document_text}

IMPORTANT: You must extract BOTH service needs AND evaluation criteria. Do not skip either.

Extract:
1. Service Needs: List ALL specific service requirements, needs, capabilities, or features mentioned in the document. Be thorough and extract every requirement you can identify.

2. Evaluation Criteria: List ALL evaluation metrics, criteria, scoring dimensions, or factors mentioned. Look for:
   - Explicit criteria (e.g., "evaluation criteria", "scoring factors", "evaluation metrics")
   - Implicit criteria mentioned in evaluation sections (e.g., completeness, cost, quality, timeliness, accuracy, reliability, performance, efficiency, scalability, security, compliance, support, documentation, experience, qualifications, methodology, approach, innovation, value, risk, etc.)
   - Any dimensions mentioned for comparing or evaluating proposals/services
   - Weighted factors or criteria with importance levels

For each evaluation criterion, identify:
- The criterion name (e.g., "Completeness", "Cost", "Quality", "Technical Approach", "Team Experience")
- A description of what it measures (be specific based on the document)
- Any weight or importance mentioned (default to 1.0 if not specified)

CRITICAL: If the document mentions evaluation criteria, scoring factors, or evaluation dimensions, you MUST extract them. Do not return an empty array for evaluation_criteria if criteria are mentioned in the document.

EVEN IF THIS IS A PARTIAL DOCUMENT SECTION: Look carefully for any mention of evaluation criteria, scoring factors, evaluation metrics, or dimensions used to assess proposals. These might be mentioned in:
- Section headers (e.g., "Evaluation Criteria", "Scoring", "Assessment Factors")
- Lists or bullet points describing how proposals will be evaluated
- Tables showing scoring weights or evaluation dimensions
- Text describing "will be evaluated on", "scored based on", "assessed according to"

Respond with a JSON object containing:
- "service_needs": array of strings (at least one item)
- "evaluation_criteria": array of objects with "name", "description", and optional "weight" (at least one item if criteria are mentioned, even if only partially visible in this section)
"""
        
        try:
            prediction = self.extract(document_text=prompt)
            
            # DSPy ChainOfThought returns prediction with reasoning and answer attributes
            # The actual response is typically in the answer or as a string representation
            response_text = ""
            
            # Try to get the response from prediction attributes
            if hasattr(prediction, 'answer'):
                response_text = str(prediction.answer)
                logger.debug(f"Got response from prediction.answer: {response_text[:500]}")
            elif hasattr(prediction, 'service_needs'):
                # If it's structured, try to get both
                if hasattr(prediction, 'evaluation_criteria'):
                    # Direct structured response
                    service_needs = prediction.service_needs if isinstance(prediction.service_needs, list) else [str(prediction.service_needs)]
                    evaluation_criteria = prediction.evaluation_criteria if isinstance(prediction.evaluation_criteria, list) else []
                    
                    # Log raw response for debugging
                    logger.debug(f"Structured response - service_needs: {len(service_needs)}, evaluation_criteria: {len(evaluation_criteria)}")
                    if evaluation_criteria:
                        logger.debug(f"Raw criteria from LLM: {evaluation_criteria}")
                    
                    # Skip JSON parsing, go to normalization
                    normalized_criteria = []
                    for criterion in evaluation_criteria:
                        if isinstance(criterion, dict):
                            normalized_criteria.append({
                                "name": criterion.get("name", "Unknown"),
                                "description": criterion.get("description", ""),
                                "weight": float(criterion.get("weight", 1.0))
                            })
                        elif isinstance(criterion, str):
                            normalized_criteria.append({
                                "name": criterion,
                                "description": f"Evaluation criterion: {criterion}",
                                "weight": 1.0
                            })
                    
                    # Normalize service_needs - ensure it's a proper list of strings
                    normalized_service_needs = []
                    if not isinstance(service_needs, list):
                        service_needs = [service_needs] if service_needs else []
                    
                    for need in service_needs:
                        if isinstance(need, str):
                            # Check if it's a string representation of an array
                            need_trimmed = need.strip()
                            if need_trimmed.startswith('[') and need_trimmed.endswith(']'):
                                try:
                                    import json
                                    parsed = json.loads(need_trimmed)
                                    if isinstance(parsed, list):
                                        normalized_service_needs.extend([str(n) for n in parsed if n])
                                    else:
                                        normalized_service_needs.append(need)
                                except (json.JSONDecodeError, ValueError):
                                    normalized_service_needs.append(need)
                            else:
                                normalized_service_needs.append(need)
                        elif isinstance(need, list):
                            normalized_service_needs.extend([str(n) for n in need if n])
                        else:
                            normalized_service_needs.append(str(need))
                    
                    service_needs = [need for need in normalized_service_needs if need]
                    logger.debug(f"Extracted {len(service_needs)} service needs and {len(normalized_criteria)} evaluation criteria")
                    return service_needs, normalized_criteria
                else:
                    response_text = str(prediction.service_needs)
                    logger.debug(f"Got service_needs but no evaluation_criteria attribute. Response: {response_text[:500]}")
            else:
                response_text = str(prediction)
                logger.debug(f"Got response as string: {response_text[:500]}")
            
            # Try to extract JSON from response
            service_needs = []
            evaluation_criteria = []
            
            if isinstance(response_text, str):
                # Try to find JSON in the response
                try:
                    # Look for JSON object in the response
                    json_start = response_text.find('{')
                    json_end = response_text.rfind('}') + 1
                    if json_start >= 0 and json_end > json_start:
                        json_str = response_text[json_start:json_end]
                        parsed = json.loads(json_str)
                        service_needs = parsed.get("service_needs", [])
                        evaluation_criteria = parsed.get("evaluation_criteria", [])
                        logger.debug(f"Parsed JSON - service_needs: {len(service_needs)}, evaluation_criteria: {len(evaluation_criteria)}")
                    else:
                        # Fallback: try to parse as direct JSON
                        parsed = json.loads(response_text)
                        service_needs = parsed.get("service_needs", [])
                        evaluation_criteria = parsed.get("evaluation_criteria", [])
                        logger.debug(f"Parsed direct JSON - service_needs: {len(service_needs)}, evaluation_criteria: {len(evaluation_criteria)}")
                except (json.JSONDecodeError, ValueError) as e:
                    # If JSON parsing fails, try to extract from structured text
                    logger.warning(f"Failed to parse JSON response: {e}. Response preview: {response_text[:200]}")
                    logger.debug(f"Full response text: {response_text}")
                    service_needs, evaluation_criteria = self._fallback_extraction(document_text)
            elif isinstance(response_text, dict):
                service_needs = response_text.get("service_needs", [])
                evaluation_criteria = response_text.get("evaluation_criteria", [])
            
            # Validate and normalize criteria
            normalized_criteria = []
            for criterion in evaluation_criteria:
                if isinstance(criterion, dict):
                    normalized_criteria.append({
                        "name": criterion.get("name", "Unknown"),
                        "description": criterion.get("description", ""),
                        "weight": float(criterion.get("weight", 1.0))
                    })
                elif isinstance(criterion, str):
                    # Single string criterion, create dict
                    normalized_criteria.append({
                        "name": criterion,
                        "description": f"Evaluation criterion: {criterion}",
                        "weight": 1.0
                    })
            
            # Ensure service_needs is a list of strings
            normalized_service_needs = []
            if not isinstance(service_needs, list):
                service_needs = [service_needs] if service_needs else []
            
            for need in service_needs:
                if isinstance(need, str):
                    # Check if it's a string representation of an array
                    need_trimmed = need.strip()
                    if need_trimmed.startswith('[') and need_trimmed.endswith(']'):
                        try:
                            import json
                            parsed = json.loads(need_trimmed)
                            if isinstance(parsed, list):
                                normalized_service_needs.extend([str(n) for n in parsed if n])
                            else:
                                normalized_service_needs.append(need)
                        except (json.JSONDecodeError, ValueError):
                            normalized_service_needs.append(need)
                    else:
                        normalized_service_needs.append(need)
                elif isinstance(need, list):
                    normalized_service_needs.extend([str(n) for n in need if n])
                else:
                    normalized_service_needs.append(str(need))
            
            service_needs = [need for need in normalized_service_needs if need]
            logger.debug(f"Extracted {len(service_needs)} service needs and {len(normalized_criteria)} evaluation criteria")
            
            return service_needs, normalized_criteria
            
        except Exception as e:
            logger.error(f"Error extracting criteria: {e}", exc_info=True)
            # Fallback extraction
            return self._fallback_extraction(document_text)
    
    def _fallback_extraction(self, text: str) -> Tuple[List[str], List[Dict]]:
        """
        Fallback extraction method when DSPy parsing fails
        Uses simple keyword-based extraction
        """
        service_needs = []
        evaluation_criteria = []
        
        # Look for common evaluation criterion keywords
        criterion_keywords = [
            "completeness", "cost", "quality", "timeliness", "accuracy",
            "reliability", "performance", "efficiency", "scalability",
            "security", "compliance", "support", "documentation"
        ]
        
        text_lower = text.lower()
        for keyword in criterion_keywords:
            if keyword in text_lower:
                evaluation_criteria.append({
                    "name": keyword.capitalize(),
                    "description": f"Evaluation based on {keyword}",
                    "weight": 1.0
                })
        
        # Extract service needs from common patterns
        # This is a simple fallback - in production, DSPy should handle this
        if not service_needs:
            service_needs = ["Service requirements extracted from document"]
        
        if not evaluation_criteria:
            evaluation_criteria = [{
                "name": "Overall Match",
                "description": "Overall match between requirements and offerings",
                "weight": 1.0
            }]
        
        return service_needs, evaluation_criteria


class CriteriaMerger(dspy.Module):
    """DSPy module to merge criteria extracted from multiple chunks"""
    
    def __init__(self):
        super().__init__()
        self.merge = dspy.ChainOfThought(
            "extracted_criteria_list -> merged_service_needs, merged_evaluation_criteria"
        )
    
    def __call__(self, extracted_criteria_list: List[Dict]) -> Tuple[List[str], List[Dict]]:
        """
        Merge criteria extracted from multiple chunks (called via __call__ instead of forward)
        
        Args:
            extracted_criteria_list: List of dicts with 'service_needs' and 'evaluation_criteria' from each chunk
            
        Returns:
            Tuple of (merged_service_needs, merged_evaluation_criteria)
        """
        return self.forward(extracted_criteria_list)
    
    def forward(self, all_extractions: List[Dict]) -> Tuple[List[str], List[Dict]]:
        """
        Merge criteria extracted from multiple chunks
        
        Args:
            all_extractions: List of dicts with 'service_needs' and 'evaluation_criteria' from each chunk
            
        Returns:
            Tuple of (merged_service_needs, merged_evaluation_criteria)
        """
        # Build prompt for merging
        extractions_text = json.dumps(all_extractions, indent=2)
        
        prompt = f"""You have extracted criteria from multiple sections of a large requirements document. 
Merge and consolidate these extractions, removing duplicates and combining similar items.

Extractions from different sections:
{extractions_text}

Tasks:
1. Merge Service Needs: Combine all service needs, removing duplicates and grouping similar ones
2. Merge Evaluation Criteria: Combine all criteria, removing duplicates. If the same criterion appears multiple times with different weights, use the highest weight. If descriptions differ, combine them into a comprehensive description.

Respond with a JSON object containing:
- "merged_service_needs": array of unique strings
- "merged_evaluation_criteria": array of unique objects with "name", "description", and "weight"
"""
        
        try:
            prediction = self.merge(extracted_criteria_list=prompt)
            
            # Parse response (similar to CriteriaExtractor)
            response_text = ""
            if hasattr(prediction, 'answer'):
                response_text = str(prediction.answer)
            elif hasattr(prediction, 'merged_service_needs'):
                if hasattr(prediction, 'merged_evaluation_criteria'):
                    service_needs = prediction.merged_service_needs if isinstance(prediction.merged_service_needs, list) else [str(prediction.merged_service_needs)]
                    evaluation_criteria = prediction.merged_evaluation_criteria if isinstance(prediction.merged_evaluation_criteria, list) else []
                    return self._normalize_merged_results(service_needs, evaluation_criteria)
                else:
                    response_text = str(prediction.merged_service_needs)
            else:
                response_text = str(prediction)
            
            # Try to parse JSON
            try:
                json_start = response_text.find('{')
                json_end = response_text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    parsed = json.loads(response_text[json_start:json_end])
                    service_needs = parsed.get("merged_service_needs", [])
                    evaluation_criteria = parsed.get("merged_evaluation_criteria", [])
                    return self._normalize_merged_results(service_needs, evaluation_criteria)
            except (json.JSONDecodeError, ValueError):
                logger.warning("Failed to parse merge response, using simple merge")
                return self._simple_merge(all_extractions)
            
        except Exception as e:
            logger.error(f"Error merging criteria: {e}", exc_info=True)
            return self._simple_merge(all_extractions)
    
    def _normalize_merged_results(self, service_needs: List, evaluation_criteria: List) -> Tuple[List[str], List[Dict]]:
        """Normalize merged results"""
        # Normalize service needs
        normalized_needs = []
        seen_needs = set()
        for need in service_needs:
            need_str = str(need).strip().lower()
            if need_str and need_str not in seen_needs:
                normalized_needs.append(str(need))
                seen_needs.add(need_str)
        
        # Normalize criteria
        normalized_criteria = []
        seen_criteria = {}
        for criterion in evaluation_criteria:
            if isinstance(criterion, dict):
                name = criterion.get("name", "Unknown").strip()
                name_lower = name.lower()
                if name_lower not in seen_criteria:
                    seen_criteria[name_lower] = {
                        "name": name,
                        "description": criterion.get("description", ""),
                        "weight": float(criterion.get("weight", 1.0))
                    }
                else:
                    # Merge descriptions and take max weight
                    existing = seen_criteria[name_lower]
                    existing["description"] = f"{existing['description']}. {criterion.get('description', '')}".strip()
                    existing["weight"] = max(existing["weight"], float(criterion.get("weight", 1.0)))
        
        normalized_criteria = list(seen_criteria.values())
        
        return normalized_needs, normalized_criteria
    
    def _simple_merge(self, all_extractions: List[Dict]) -> Tuple[List[str], List[Dict]]:
        """Simple merge without DSPy - deduplicate and combine"""
        all_service_needs = []
        all_criteria = {}
        
        for extraction in all_extractions:
            # Collect service needs
            needs = extraction.get("service_needs", [])
            if isinstance(needs, list):
                all_service_needs.extend(needs)
            
            # Collect criteria
            criteria = extraction.get("evaluation_criteria", [])
            for criterion in criteria:
                if isinstance(criterion, dict):
                    name = criterion.get("name", "Unknown")
                    name_lower = name.lower()
                    if name_lower not in all_criteria:
                        all_criteria[name_lower] = criterion
                    else:
                        # Merge: take max weight, combine descriptions
                        existing = all_criteria[name_lower]
                        existing["description"] = f"{existing.get('description', '')}. {criterion.get('description', '')}".strip()
                        existing["weight"] = max(existing.get("weight", 1.0), criterion.get("weight", 1.0))
        
        # Deduplicate service needs
        unique_needs = []
        seen = set()
        for need in all_service_needs:
            need_lower = str(need).strip().lower()
            if need_lower and need_lower not in seen:
                unique_needs.append(str(need))
                seen.add(need_lower)
        
        return unique_needs, list(all_criteria.values())


async def extract_criteria_from_document(document_text: str, chunks: Optional[List[Dict]] = None) -> Tuple[List[str], List[Dict]]:
    """
    Extract service needs and evaluation criteria from Document A
    Supports both full-text (small docs) and chunked (large docs) extraction
    
    Args:
        document_text: Full text content of Document A
        chunks: Optional pre-chunked document (if provided, uses chunked extraction)
        
    Returns:
        Tuple of (service_needs, evaluation_criteria)
    """
    # Initialize DSPy if not already done
    get_dspy_lm()
    
    # Check if we should use chunked extraction
    token_count = get_token_count(document_text)
    
    # If chunks provided or document is too large, use chunked extraction
    if chunks or token_count > MAX_EXTRACTION_TOKENS:
        logger.info(f"Using chunked extraction (tokens: {token_count}, chunks: {len(chunks) if chunks else 0})")
        return await extract_criteria_from_chunks(document_text, chunks)
    else:
        logger.info(f"Using full-text extraction (tokens: {token_count})")
        # Full-text extraction (existing logic)
        extractor = CriteriaExtractor()
        service_needs, evaluation_criteria = extractor(document_text=document_text)
        return service_needs, evaluation_criteria


async def extract_criteria_from_chunks(document_text: str, chunks: Optional[List[Dict]] = None) -> Tuple[List[str], List[Dict]]:
    """
    Extract criteria from chunks and merge results
    
    Args:
        document_text: Full text (for fallback)
        chunks: List of chunk dicts with 'text' field
        
    Returns:
        Tuple of (service_needs, evaluation_criteria)
    """
    from app.services.chunking_service import chunk_document
    
    # If chunks not provided, chunk the document
    if not chunks:
        logger.info("Chunking Document A for criteria extraction")
        metadata = {"chunk_type": "criteria_extraction"}
        chunks = await chunk_document(document_text, metadata)
    
    if not chunks:
        logger.warning("No chunks created, falling back to full-text extraction")
        extractor = CriteriaExtractor()
        return extractor(document_text=document_text[:MAX_EXTRACTION_TOKENS * 4])  # Rough char limit
    
    logger.info(f"Extracting criteria from {len(chunks)} chunks (processing in parallel)")
    
    # Extract from chunks in parallel for better performance
    def extract_from_chunk_sync(chunk_data: Dict, chunk_index: int, total_chunks: int, all_chunks: List[Dict]) -> Optional[Dict]:
        """Extract criteria from a single chunk (synchronous function for thread pool)"""
        chunk_text = chunk_data.get("text", "")
        if not chunk_text.strip():
            return None
        
        # Add context from adjacent chunks for better extraction
        # Increased from 1 to 3 to capture more context for criteria extraction
        context_window = 3  # Include 3 chunks before and after for context
        start_idx = max(0, chunk_index - context_window)
        end_idx = min(len(all_chunks), chunk_index + context_window + 1)
        
        # Build context-aware chunk text
        context_parts = []
        for idx in range(start_idx, end_idx):
            if idx < len(all_chunks):
                context_parts.append(all_chunks[idx].get("text", ""))
        
        enhanced_chunk_text = "\n\n--- Context from adjacent sections ---\n\n".join(context_parts)
        
        try:
            logger.info(f"Extracting from chunk {chunk_index + 1}/{total_chunks} (with context from chunks {start_idx + 1}-{end_idx})")
            extractor = CriteriaExtractor()
            service_needs, evaluation_criteria = extractor(document_text=enhanced_chunk_text)
            
            # Log extraction results for debugging
            if evaluation_criteria:
                logger.debug(f"Chunk {chunk_index + 1} extracted {len(evaluation_criteria)} criteria: {[c.get('name', 'Unknown') for c in evaluation_criteria]}")
            else:
                logger.debug(f"Chunk {chunk_index + 1} extracted 0 criteria (service needs: {len(service_needs)})")
            
            return {
                "service_needs": service_needs,
                "evaluation_criteria": evaluation_criteria,
                "chunk_index": chunk_index
            }
        except Exception as e:
            logger.warning(f"Failed to extract from chunk {chunk_index + 1}: {e}", exc_info=True)
            return None
    
    async def extract_from_chunk_async(chunk_data: Dict, chunk_index: int, total_chunks: int, all_chunks: List[Dict]) -> Optional[Dict]:
        """Async wrapper for synchronous extraction"""
        # Run synchronous extraction in thread pool
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            extract_from_chunk_sync,
            chunk_data,
            chunk_index,
            total_chunks,
            all_chunks
        )
    
    # Process chunks in parallel with a concurrency limit
    MAX_CONCURRENT_EXTRACTIONS = 3  # Limit concurrent API calls
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_EXTRACTIONS)
    
    async def extract_with_limit(chunk_data: Dict, chunk_index: int, total_chunks: int, all_chunks: List[Dict]):
        """Extract with semaphore limit"""
        async with semaphore:
            return await extract_from_chunk_async(chunk_data, chunk_index, total_chunks, all_chunks)
    
    # Create tasks for all chunks
    tasks = [
        extract_with_limit(chunk, i, len(chunks), chunks)
        for i, chunk in enumerate(chunks)
    ]
    
    # Execute all extractions in parallel
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Filter out None results and exceptions
    all_extractions = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.warning(f"Chunk {i + 1} extraction raised exception: {result}")
            continue
        if result is not None:
            all_extractions.append(result)
    
    if not all_extractions:
        logger.warning("No extractions succeeded, using fallback")
        extractor = CriteriaExtractor()
        return extractor._fallback_extraction(document_text[:5000])
    
    # Merge extractions
    logger.info(f"Merging {len(all_extractions)} successful extractions from {len(chunks)} chunks")
    
    # Count criteria found before merging
    total_criteria_before_merge = sum(len(ext.get("evaluation_criteria", [])) for ext in all_extractions)
    logger.info(f"Total criteria found across all chunks before merging: {total_criteria_before_merge}")
    
    merger = CriteriaMerger()
    merged_needs, merged_criteria = merger(extracted_criteria_list=all_extractions)
    
    logger.info(f"Merged result: {len(merged_needs)} service needs, {len(merged_criteria)} criteria")
    
    # If no criteria found after chunked extraction, try full-document extraction
    if not merged_criteria:
        logger.warning("No criteria found in chunked extraction, attempting full-document extraction")
        try:
            # Try extracting from full document (truncated to reasonable size)
            # Focus on sections that likely contain criteria
            extractor = CriteriaExtractor()
            
            # Try to find criteria-rich sections by searching for keywords
            criteria_keywords = [
                "evaluation criteria", "scoring", "assessment", "evaluation factors",
                "evaluation metrics", "scoring factors", "evaluation dimensions",
                "will be evaluated", "scored based on", "assessed according"
            ]
            
            # Search for chunks that might contain criteria
            criteria_rich_chunks = []
            for i, chunk in enumerate(chunks):
                chunk_text_lower = chunk.get("text", "").lower()
                if any(keyword in chunk_text_lower for keyword in criteria_keywords):
                    criteria_rich_chunks.append(i)
            
            if criteria_rich_chunks:
                logger.info(f"Found {len(criteria_rich_chunks)} chunks with criteria keywords, extracting from those sections")
                # Extract from criteria-rich chunks with extended context
                criteria_sections = []
                for chunk_idx in criteria_rich_chunks[:5]:  # Limit to top 5
                    start = max(0, chunk_idx - 5)
                    end = min(len(chunks), chunk_idx + 6)
                    section_text = "\n\n---\n\n".join([
                        chunks[i].get("text", "") 
                        for i in range(start, end)
                    ])
                    criteria_sections.append(section_text)
                
                # Try extraction from criteria-rich sections
                for i, section_text in enumerate(criteria_sections):
                    try:
                        section_needs, section_criteria = extractor(document_text=section_text)
                        if section_criteria:
                            logger.info(f"Found {len(section_criteria)} criteria in criteria-rich section {i+1}")
                            merged_criteria.extend(section_criteria)
                            merged_needs.extend(section_needs)
                    except Exception as e:
                        logger.warning(f"Failed to extract from criteria-rich section {i+1}: {e}")
            
            # If still no criteria, try full document (first 15000 chars which is ~4000 tokens)
            if not merged_criteria and document_text:
                logger.info("Attempting extraction from full document (truncated)")
                full_doc_sample = document_text[:15000]  # Sample first part of document
                full_needs, full_criteria = extractor(document_text=full_doc_sample)
                if full_criteria:
                    logger.info(f"Found {len(full_criteria)} criteria in full document sample")
                    merged_criteria.extend(full_criteria)
                    merged_needs.extend(full_needs)
            
            # Deduplicate criteria by name
            seen_criteria = {}
            deduplicated_criteria = []
            for criterion in merged_criteria:
                name = criterion.get("name", "Unknown").lower()
                if name not in seen_criteria:
                    seen_criteria[name] = criterion
                    deduplicated_criteria.append(criterion)
            merged_criteria = deduplicated_criteria
            
            # Deduplicate service needs
            seen_needs = set()
            deduplicated_needs = []
            for need in merged_needs:
                need_lower = str(need).strip().lower()
                if need_lower and need_lower not in seen_needs:
                    seen_needs.add(need_lower)
                    deduplicated_needs.append(need)
            merged_needs = deduplicated_needs
            
            logger.info(f"After full-document fallback: {len(merged_needs)} service needs, {len(merged_criteria)} criteria")
        except Exception as e:
            logger.error(f"Full-document extraction fallback failed: {e}", exc_info=True)
    
    return merged_needs, merged_criteria

