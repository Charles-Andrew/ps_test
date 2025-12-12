"""
Celery task for document evaluation processing
Extracts text, chunks documents, evaluates Document B against Document A
"""
from celery_app import app as celery_app
from pymongo import AsyncMongoClient
import asyncio
from app.config import settings
from app.models import (
    EvaluationDocument,
    DocumentEvaluation,
    EvaluationResult,
    EvaluationChunk
)
from app.database import resolve_mongodb_uri
from app.services.chunking_service import chunk_document, get_token_count
from app.services.document_evaluator import evaluate_documents
from app.services.pinecone_service import upsert_chunks, delete_namespace
from app.services.criteria_extractor import MAX_EXTRACTION_TOKENS
from pypdf import PdfReader
from datetime import datetime
import logging
import os
import warnings

logger = logging.getLogger(__name__)

# Suppress pypdf warnings
warnings.filterwarnings('ignore', category=UserWarning, module='pypdf')
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF file"""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            try:
                reader = PdfReader(file_path, strict=False)
            except TypeError:
                reader = PdfReader(file_path)
        
        # Extract text from all pages
        text_parts = []
        for page_num, page in enumerate(reader.pages, 1):
            page_text = page.extract_text()
            if page_text.strip():
                text_parts.append(f"--- Page {page_num} ---\n{page_text}")
        
        full_text = "\n\n".join(text_parts)
        return full_text
    except Exception as e:
        logger.error(f"Failed to extract text from PDF: {e}")
        raise


async def _evaluate_documents_async(evaluation_id: str):
    """
    Async function to evaluate documents
    1. Extract text from both PDFs
    2. Chunk Document B
    3. Extract criteria from Document A
    4. Evaluate Document B against criteria
    5. Store results
    """
    logger.info(f"Starting _evaluate_documents_async for evaluation_id={evaluation_id}")
    
    # Resolve MongoDB URI
    resolved_uri = resolve_mongodb_uri(settings.MONGODB_URL)
    
    # Create MongoDB client
    client = AsyncMongoClient(resolved_uri)
    db_name = settings.DATABASE_NAME
    logger.info(f"[Document Evaluation Task] Using database: {db_name}")
    db = client[db_name]
    
    try:
        # Initialize Beanie
        from beanie import init_beanie
        await init_beanie(
            database=db,
            document_models=[
                EvaluationDocument,
                DocumentEvaluation,
                EvaluationResult,
                EvaluationChunk
            ]
        )
        
        # Fetch evaluation
        evaluation = await DocumentEvaluation.get(evaluation_id)
        if not evaluation:
            logger.error(f"DocumentEvaluation {evaluation_id} not found")
            return
        
        # Update status to processing
        evaluation.status = 'processing'
        await evaluation.save()
        
        # Validate that both documents are provided
        if not evaluation.doc_a_id:
            error_msg = "Document A is required for evaluation"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not evaluation.doc_b_id:
            error_msg = "Document B is required for evaluation"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        # Fetch documents
        doc_a = await EvaluationDocument.get(evaluation.doc_a_id)
        doc_b = await EvaluationDocument.get(evaluation.doc_b_id)
        
        if not doc_a:
            error_msg = f"Document A {evaluation.doc_a_id} not found"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not doc_b:
            error_msg = f"Document B {evaluation.doc_b_id} not found"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        # Resolve file paths
        def resolve_path(file_path: str) -> str:
            if os.path.isabs(file_path):
                return file_path
            return os.path.normpath(os.path.join(settings.MEDIA_ROOT, file_path))
        
        doc_a_path = resolve_path(doc_a.file_path)
        doc_b_path = resolve_path(doc_b.file_path)
        
        # Validate files exist
        if not os.path.exists(doc_a_path):
            error_msg = f"Document A file not found: {doc_a_path}"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not os.path.exists(doc_b_path):
            error_msg = f"Document B file not found: {doc_b_path}"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info(f"Processing evaluation: {doc_a.original_filename} vs {doc_b.original_filename}")
        
        # Step 1: Extract text from both documents
        logger.info("Extracting text from Document A")
        doc_a_text = extract_text_from_pdf(doc_a_path)
        if not doc_a_text.strip():
            error_msg = "No text could be extracted from Document A"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info("Extracting text from Document B")
        doc_b_text = extract_text_from_pdf(doc_b_path)
        if not doc_b_text.strip():
            error_msg = "No text could be extracted from Document B"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info(f"Extracted {len(doc_a_text)} chars from Doc A, {len(doc_b_text)} chars from Doc B")
        
        # Step 1.5: Chunk Document A if needed (for large documents)
        logger.info("Checking if Document A needs chunking")
        doc_a_token_count = get_token_count(doc_a_text)
        doc_a_chunks_data = None
        
        if doc_a_token_count > MAX_EXTRACTION_TOKENS:
            logger.info(f"Document A is large ({doc_a_token_count} tokens), chunking for extraction")
            doc_a_metadata = {
                "document_id": evaluation.doc_a_id,
                "evaluation_id": evaluation_id,
                "filename": doc_a.original_filename,
                "chunk_type": "criteria_extraction"
            }
            doc_a_chunks_data = await chunk_document(doc_a_text, doc_a_metadata)
            logger.info(f"Created {len(doc_a_chunks_data) if doc_a_chunks_data else 0} chunks from Document A")
        else:
            logger.info(f"Document A is small enough ({doc_a_token_count} tokens), using full-text extraction")
        
        # Step 1.6: Index Document A chunks in Pinecone (for requirement context retrieval)
        doc_a_pinecone_chunks = []
        if doc_a_chunks_data:
            logger.info("Indexing Document A chunks in Pinecone for requirement context")
            try:
                for chunk_data in doc_a_chunks_data:
                    chunk_id = f"eval_{evaluation_id}_doc_a_chunk_{chunk_data['chunk_index']}"
                    flat_metadata = {
                        "document_id": evaluation.doc_a_id,
                        "evaluation_id": evaluation_id,
                        "chunk_index": chunk_data["chunk_index"],
                        "filename": doc_a.original_filename,
                        "document_type": "requirements"  # Mark as requirements document
                    }
                    for key, value in chunk_data.get("metadata", {}).items():
                        if isinstance(value, (dict, list)) and not isinstance(value, str):
                            logger.warning(f"Skipping nested metadata field '{key}' in chunk {chunk_id}")
                        else:
                            flat_metadata[key] = value
                    
                    doc_a_pinecone_chunks.append({
                        "_id": chunk_id,
                        "text": chunk_data["text"],
                        "metadata": flat_metadata
                    })
                
                # Upsert Document A chunks to same namespace (with document_type metadata for filtering)
                await upsert_chunks(
                    user_id=evaluation.user_id,
                    kb_id=f"eval_{evaluation_id}",
                    chunks=doc_a_pinecone_chunks,
                    embeddings=None,
                    index_type="doc_evaluator"
                )
                logger.info(f"Indexed {len(doc_a_pinecone_chunks)} Document A chunks in Pinecone")
            except Exception as e:
                logger.warning(f"Failed to index Document A chunks: {e}. Will use in-memory chunks.")
            
            # Save Document A chunks to EvaluationChunk for later retrieval (even if Pinecone failed)
            try:
                for chunk_data in doc_a_chunks_data:
                    chunk = EvaluationChunk(
                        document_id=evaluation.doc_a_id,
                        evaluation_id=evaluation_id,
                        chunk_index=chunk_data.get("chunk_index", 0),
                        text=chunk_data.get("text", ""),
                        token_count=chunk_data.get("token_count", 0),
                        metadata={
                            **chunk_data.get("metadata", {}),
                            "document_type": "requirements",
                            "filename": doc_a.original_filename
                        }
                    )
                    await chunk.insert()
                logger.info(f"Saved {len(doc_a_chunks_data)} Document A chunks to EvaluationChunk")
            except Exception as e:
                logger.error(f"Failed to save Document A chunks to EvaluationChunk: {e}")
        elif doc_a_token_count <= MAX_EXTRACTION_TOKENS:
            # For small documents, create a single chunk for indexing
            logger.info("Indexing Document A (small document) in Pinecone")
            try:
                doc_a_pinecone_chunks = [{
                    "_id": f"eval_{evaluation_id}_doc_a_full",
                    "text": doc_a_text,
                    "metadata": {
                        "document_id": evaluation.doc_a_id,
                        "evaluation_id": evaluation_id,
                        "filename": doc_a.original_filename,
                        "document_type": "requirements"
                    }
                }]
                await upsert_chunks(
                    user_id=evaluation.user_id,
                    kb_id=f"eval_{evaluation_id}",
                    chunks=doc_a_pinecone_chunks,
                    embeddings=None,
                    index_type="doc_evaluator"
                )
                logger.info("Indexed Document A in Pinecone")
            except Exception as e:
                logger.warning(f"Failed to index Document A: {e}")
            
            # Save Document A as a single chunk to EvaluationChunk (even if Pinecone failed)
            try:
                chunk = EvaluationChunk(
                    document_id=evaluation.doc_a_id,
                    evaluation_id=evaluation_id,
                    chunk_index=0,
                    text=doc_a_text,
                    token_count=get_token_count(doc_a_text),
                    metadata={
                        "document_type": "requirements",
                        "filename": doc_a.original_filename
                    }
                )
                await chunk.insert()
                logger.info("Saved Document A chunk to EvaluationChunk")
            except Exception as e:
                logger.error(f"Failed to save Document A chunk to EvaluationChunk: {e}")
        
        # Step 2: Chunk Document B for semantic search
        logger.info("Chunking Document B")
        doc_b_metadata = {
            "document_id": evaluation.doc_b_id,
            "evaluation_id": evaluation_id,
            "filename": doc_b.original_filename
        }
        doc_b_chunks_data = await chunk_document(doc_b_text, doc_b_metadata)
        
        if not doc_b_chunks_data:
            logger.warning("No chunks created from Document B, using full text")
            doc_b_chunks_data = [{
                "text": doc_b_text[:5000],  # Limit for token constraints
                "token_count": len(doc_b_text[:5000]),
                "metadata": doc_b_metadata,
                "chunk_index": 0
            }]
        
        logger.info(f"Created {len(doc_b_chunks_data)} chunks from Document B")
        
        # Step 2.5: Index Document B chunks in Pinecone with evaluation-specific namespace
        logger.info("Indexing Document B chunks in Pinecone")
        try:
            # Prepare chunks for Pinecone upsert
            pinecone_chunks = []
            for chunk_data in doc_b_chunks_data:
                # Create a unique ID for each chunk
                chunk_id = f"eval_{evaluation_id}_chunk_{chunk_data['chunk_index']}"
                
                # Prepare metadata (must be flat)
                flat_metadata = {
                    "document_id": evaluation.doc_b_id,
                    "evaluation_id": evaluation_id,
                    "chunk_index": chunk_data["chunk_index"],
                    "filename": doc_b.original_filename,
                    "document_type": "offerings"  # Mark as service offerings document
                }
                # Add chunk metadata (flatten if needed)
                for key, value in chunk_data.get("metadata", {}).items():
                    if isinstance(value, (dict, list)) and not isinstance(value, str):
                        # Skip nested objects - Pinecone doesn't support them
                        logger.warning(f"Skipping nested metadata field '{key}' in chunk {chunk_id}")
                    else:
                        flat_metadata[key] = value
                
                pinecone_chunks.append({
                    "_id": chunk_id,
                    "text": chunk_data["text"],
                    "metadata": flat_metadata
                })
            
            # Upsert to Pinecone with evaluation-specific namespace
            await upsert_chunks(
                user_id=evaluation.user_id,
                kb_id=f"eval_{evaluation_id}",  # Use evaluation_id as kb_id for namespace
                chunks=pinecone_chunks,
                embeddings=None,  # Use integrated embeddings
                index_type="doc_evaluator"
            )
            logger.info(f"Indexed {len(pinecone_chunks)} chunks in Pinecone")
        except Exception as e:
            logger.warning(f"Failed to index chunks in Pinecone: {e}. Continuing with in-memory chunks.")
            # Continue without Pinecone - will use chunks directly
        
        # Save Document B chunks to EvaluationChunk for later retrieval (even if Pinecone failed)
        try:
            for chunk_data in doc_b_chunks_data:
                chunk = EvaluationChunk(
                    document_id=evaluation.doc_b_id,
                    evaluation_id=evaluation_id,
                    chunk_index=chunk_data.get("chunk_index", 0),
                    text=chunk_data.get("text", ""),
                    token_count=chunk_data.get("token_count", 0),
                    metadata={
                        **chunk_data.get("metadata", {}),
                        "document_type": "offerings",
                        "filename": doc_b.original_filename
                    }
                )
                await chunk.insert()
            logger.info(f"Saved {len(doc_b_chunks_data)} Document B chunks to EvaluationChunk")
        except Exception as e:
            logger.error(f"Failed to save Document B chunks to EvaluationChunk: {e}")
        
        # Step 3: Evaluate documents
        logger.info("Evaluating documents")
        service_needs, evaluation_criteria, criterion_results = await evaluate_documents(
            doc_a_text=doc_a_text,
            doc_a_chunks=doc_a_chunks_data,  # Pass chunks if Document A was chunked
            doc_b_text=doc_b_text,
            doc_b_chunks=doc_b_chunks_data,
            user_id=evaluation.user_id,
            evaluation_id=evaluation_id
        )
        
        # Step 4: Store results
        logger.info("Storing evaluation results")
        logger.info(f"service_needs received from evaluate_documents: type={type(service_needs)}, length={len(service_needs) if isinstance(service_needs, list) else 'N/A'}")
        if isinstance(service_needs, list) and len(service_needs) > 0:
            logger.info(f"First service_need item: type={type(service_needs[0])}, preview={str(service_needs[0])[:200]}")
        
        # Update evaluation with extracted criteria
        # Ensure service_needs is a proper list (not a string representation)
        cleaned_service_needs = []
        if isinstance(service_needs, str):
            try:
                import json
                service_needs = json.loads(service_needs)
            except (json.JSONDecodeError, ValueError):
                logger.warning(f"Failed to parse service_needs as JSON, treating as single item")
                service_needs = [service_needs]
        
        if not isinstance(service_needs, list):
            service_needs = [service_needs] if service_needs else []
        
        # Ensure all items in service_needs are strings, not nested arrays or string representations
        for need in service_needs:
            if isinstance(need, list):
                cleaned_service_needs.extend([str(n) for n in need if n])
            elif isinstance(need, str):
                # Check if it's a string representation of an array
                need_trimmed = need.strip()
                if need_trimmed.startswith('[') and need_trimmed.endswith(']'):
                    try:
                        import json
                        parsed = json.loads(need_trimmed)
                        if isinstance(parsed, list):
                            cleaned_service_needs.extend([str(n) for n in parsed if n])
                        else:
                            cleaned_service_needs.append(need)
                    except (json.JSONDecodeError, ValueError):
                        cleaned_service_needs.append(need)
                else:
                    cleaned_service_needs.append(need)
            else:
                cleaned_service_needs.append(str(need))
        
        # Final validation before saving
        if not isinstance(cleaned_service_needs, list):
            logger.error(f"cleaned_service_needs is not a list! Type: {type(cleaned_service_needs)}")
            cleaned_service_needs = []
        elif len(cleaned_service_needs) == 1 and isinstance(cleaned_service_needs[0], str) and cleaned_service_needs[0].strip().startswith('['):
            logger.warning("cleaned_service_needs still contains a single string array representation, attempting one more parse")
            try:
                import json
                parsed = json.loads(cleaned_service_needs[0])
                if isinstance(parsed, list):
                    cleaned_service_needs = [str(n) for n in parsed if n]
            except (json.JSONDecodeError, ValueError):
                pass
        
        logger.info(f"Saving {len(cleaned_service_needs)} service needs to database")
        evaluation.service_needs = cleaned_service_needs
        evaluation.evaluation_criteria = evaluation_criteria
        
        # Calculate overall score (weighted average)
        total_weight = sum(c.get("weight", 1.0) for c in evaluation_criteria)
        weighted_sum = 0.0
        
        # Store individual results and calculate scores
        criterion_scores = {}
        for criterion in evaluation_criteria:
            criterion_name = criterion.get("name", "Unknown")
            result = criterion_results.get(criterion_name, {})
            score = result.get("score")
            if score is None:
                raise ValueError(f"No score returned for criterion '{criterion['name']}'")
            weight = criterion.get("weight", 1.0)
            
            criterion_scores[criterion_name] = score
            weighted_sum += score * weight
            
            # Create EvaluationResult record
            eval_result = EvaluationResult(
                evaluation_id=evaluation_id,
                criterion_name=criterion_name,
                criterion_description=criterion.get("description", ""),
                score=score,
                explanation=result.get("explanation", ""),
                highlights=result.get("highlights", {})
            )
            await eval_result.insert()
        
        # Calculate overall score
        if total_weight > 0:
            evaluation.overall_score = weighted_sum / total_weight
        else:
            evaluation.overall_score = sum(criterion_scores.values()) / len(criterion_scores) if criterion_scores else 0.0
        
        evaluation.criterion_scores = criterion_scores
        evaluation.status = 'completed'
        evaluation.session_status = 'completed'  # Mark session as completed
        evaluation.completed_at = datetime.utcnow()
        await evaluation.save()
        
        logger.info(f"Evaluation {evaluation_id} completed successfully. Overall score: {evaluation.overall_score:.2f}")
        
        # Cleanup: Delete Pinecone namespace after evaluation (optional - you may want to keep for history)
        # Uncomment if you want to clean up immediately after evaluation
        # try:
        #     await delete_namespace(evaluation.user_id, f"eval_{evaluation_id}", index_type="doc_evaluator")
        #     logger.info(f"Cleaned up Pinecone namespace for evaluation {evaluation_id}")
        # except Exception as e:
        #     logger.warning(f"Failed to cleanup Pinecone namespace: {e}")
        
    except Exception as e:
        logger.error(f"Evaluation {evaluation_id} processing failed: {str(e)}", exc_info=True)
        
        try:
            evaluation = await DocumentEvaluation.get(evaluation_id)
            if evaluation:
                evaluation.status = 'failed'
                evaluation.error_message = str(e)
                await evaluation.save()
        except Exception:
            pass
        
        raise
    
    finally:
        await client.close()


async def _reanalyze_evaluation_async(evaluation_id: str):
    """
    Re-analyze an evaluation using existing chunks (skips chunking and storing)
    1. Extract text from both PDFs (still needed for evaluation)
    2. Retrieve existing chunks from DocumentChunk
    3. Extract criteria from Document A (using existing chunks if available)
    4. Evaluate Document B against criteria (using existing chunks)
    5. Store new results
    """
    logger.info(f"Starting _reanalyze_evaluation_async for evaluation_id={evaluation_id}")
    
    # Resolve MongoDB URI
    resolved_uri = resolve_mongodb_uri(settings.MONGODB_URL)
    
    # Create MongoDB client
    client = AsyncMongoClient(resolved_uri)
    db_name = settings.DATABASE_NAME
    logger.info(f"[Document Evaluation Reanalyze Task] Using database: {db_name}")
    db = client[db_name]
    
    try:
        # Initialize Beanie
        from beanie import init_beanie
        await init_beanie(
            database=db,
            document_models=[
                EvaluationDocument,
                DocumentEvaluation,
                EvaluationResult,
                EvaluationChunk
            ]
        )
        
        # Fetch evaluation
        evaluation = await DocumentEvaluation.get(evaluation_id)
        if not evaluation:
            logger.error(f"DocumentEvaluation {evaluation_id} not found")
            return
        
        # Update status to processing
        evaluation.status = 'processing'
        await evaluation.save()
        
        # Validate that both documents are provided
        if not evaluation.doc_a_id:
            error_msg = "Document A is required for evaluation"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not evaluation.doc_b_id:
            error_msg = "Document B is required for evaluation"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        # Fetch documents
        doc_a = await EvaluationDocument.get(evaluation.doc_a_id)
        doc_b = await EvaluationDocument.get(evaluation.doc_b_id)
        
        if not doc_a:
            error_msg = f"Document A {evaluation.doc_a_id} not found"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not doc_b:
            error_msg = f"Document B {evaluation.doc_b_id} not found"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        # Resolve file paths
        def resolve_path(file_path: str) -> str:
            if os.path.isabs(file_path):
                return file_path
            return os.path.normpath(os.path.join(settings.MEDIA_ROOT, file_path))
        
        doc_a_path = resolve_path(doc_a.file_path)
        doc_b_path = resolve_path(doc_b.file_path)
        
        # Validate files exist
        if not os.path.exists(doc_a_path):
            error_msg = f"Document A file not found: {doc_a_path}"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        if not os.path.exists(doc_b_path):
            error_msg = f"Document B file not found: {doc_b_path}"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info(f"Re-analyzing evaluation: {doc_a.original_filename} vs {doc_b.original_filename}")
        
        # Step 1: Extract text from both documents (still needed for evaluation)
        logger.info("Extracting text from Document A")
        doc_a_text = extract_text_from_pdf(doc_a_path)
        if not doc_a_text.strip():
            error_msg = "No text could be extracted from Document A"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info("Extracting text from Document B")
        doc_b_text = extract_text_from_pdf(doc_b_path)
        if not doc_b_text.strip():
            error_msg = "No text could be extracted from Document B"
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        logger.info(f"Extracted {len(doc_a_text)} chars from Doc A, {len(doc_b_text)} chars from Doc B")
        
        # Step 2: Retrieve existing chunks from EvaluationChunk
        logger.info(f"Retrieving existing chunks for evaluation_id={evaluation_id}")
        
        # Get all chunks for this evaluation
        all_chunks = await EvaluationChunk.find({'evaluation_id': evaluation_id}).to_list()
        
        if not all_chunks:
            error_msg = f"No existing chunks found for evaluation {evaluation_id}. Please run full evaluation first."
            logger.error(error_msg)
            evaluation.status = 'failed'
            evaluation.error_message = error_msg
            await evaluation.save()
            return
        
        # Separate chunks by document
        doc_a_chunks_data = []
        doc_b_chunks_data = []
        
        for chunk in all_chunks:
            chunk_data = {
                "text": chunk.text,
                "token_count": chunk.token_count,
                "metadata": chunk.metadata,
                "chunk_index": chunk.chunk_index
            }
            
            # Determine if this is Document A or B chunk based on document_id or metadata
            metadata = chunk.metadata or {}
            document_id = chunk.document_id
            
            if (document_id == evaluation.doc_a_id or 
                metadata.get("document_type") == "requirements"):
                doc_a_chunks_data.append(chunk_data)
            elif (document_id == evaluation.doc_b_id or 
                  metadata.get("document_type") == "offerings"):
                doc_b_chunks_data.append(chunk_data)
        
        # Sort by chunk_index
        doc_a_chunks_data.sort(key=lambda x: x.get("chunk_index", 0))
        doc_b_chunks_data.sort(key=lambda x: x.get("chunk_index", 0))
        
        logger.info(f"Retrieved {len(doc_a_chunks_data)} Document A chunks and {len(doc_b_chunks_data)} Document B chunks")
        
        if not doc_b_chunks_data:
            logger.warning("No Document B chunks found, using full text")
            doc_b_chunks_data = [{
                "text": doc_b_text[:5000],
                "token_count": len(doc_b_text[:5000]),
                "metadata": {"document_id": evaluation.doc_b_id},
                "chunk_index": 0
            }]
        
        # Step 3: Evaluate documents (using existing chunks, Pinecone already has them indexed)
        logger.info("Re-evaluating documents using existing chunks")
        service_needs, evaluation_criteria, criterion_results = await evaluate_documents(
            doc_a_text=doc_a_text,
            doc_a_chunks=doc_a_chunks_data if doc_a_chunks_data else None,
            doc_b_text=doc_b_text,
            doc_b_chunks=doc_b_chunks_data,
            user_id=evaluation.user_id,
            evaluation_id=evaluation_id
        )
        
        # Step 4: Store results (delete old results first)
        logger.info("Storing new evaluation results")
        logger.info(f"service_needs received from evaluate_documents: type={type(service_needs)}, length={len(service_needs) if isinstance(service_needs, list) else 'N/A'}")
        if isinstance(service_needs, list) and len(service_needs) > 0:
            logger.info(f"First service_need item: type={type(service_needs[0])}, preview={str(service_needs[0])[:200]}")
        
        # Delete existing results
        existing_results = await EvaluationResult.find({'evaluation_id': evaluation_id}).to_list()
        for result in existing_results:
            await result.delete()
        logger.info(f"Deleted {len(existing_results)} existing results")
        
        # Update evaluation with extracted criteria
        # Ensure service_needs is a proper list (not a string representation)
        cleaned_service_needs = []
        if isinstance(service_needs, str):
            try:
                import json
                service_needs = json.loads(service_needs)
            except (json.JSONDecodeError, ValueError):
                logger.warning(f"Failed to parse service_needs as JSON, treating as single item")
                service_needs = [service_needs]
        
        if not isinstance(service_needs, list):
            service_needs = [service_needs] if service_needs else []
        
        # Ensure all items in service_needs are strings, not nested arrays or string representations
        for need in service_needs:
            if isinstance(need, list):
                cleaned_service_needs.extend([str(n) for n in need if n])
            elif isinstance(need, str):
                # Check if it's a string representation of an array
                need_trimmed = need.strip()
                if need_trimmed.startswith('[') and need_trimmed.endswith(']'):
                    try:
                        import json
                        parsed = json.loads(need_trimmed)
                        if isinstance(parsed, list):
                            cleaned_service_needs.extend([str(n) for n in parsed if n])
                        else:
                            cleaned_service_needs.append(need)
                    except (json.JSONDecodeError, ValueError):
                        cleaned_service_needs.append(need)
                else:
                    cleaned_service_needs.append(need)
            else:
                cleaned_service_needs.append(str(need))
        
        # Final validation before saving
        if not isinstance(cleaned_service_needs, list):
            logger.error(f"cleaned_service_needs is not a list! Type: {type(cleaned_service_needs)}")
            cleaned_service_needs = []
        elif len(cleaned_service_needs) == 1 and isinstance(cleaned_service_needs[0], str) and cleaned_service_needs[0].strip().startswith('['):
            logger.warning("cleaned_service_needs still contains a single string array representation, attempting one more parse")
            try:
                import json
                parsed = json.loads(cleaned_service_needs[0])
                if isinstance(parsed, list):
                    cleaned_service_needs = [str(n) for n in parsed if n]
            except (json.JSONDecodeError, ValueError):
                pass
        
        logger.info(f"Saving {len(cleaned_service_needs)} service needs to database")
        evaluation.service_needs = cleaned_service_needs
        evaluation.evaluation_criteria = evaluation_criteria
        
        # Calculate overall score (weighted average)
        total_weight = sum(c.get("weight", 1.0) for c in evaluation_criteria)
        weighted_sum = 0.0
        
        # Store individual results and calculate scores
        criterion_scores = {}
        for criterion in evaluation_criteria:
            criterion_name = criterion.get("name", "Unknown")
            result = criterion_results.get(criterion_name, {})
            score = result.get("score")
            if score is None:
                raise ValueError(f"No score returned for criterion '{criterion['name']}'")
            weight = criterion.get("weight", 1.0)
            
            criterion_scores[criterion_name] = score
            weighted_sum += score * weight
            
            # Create EvaluationResult record
            eval_result = EvaluationResult(
                evaluation_id=evaluation_id,
                criterion_name=criterion_name,
                criterion_description=criterion.get("description", ""),
                score=score,
                explanation=result.get("explanation", ""),
                highlights=result.get("highlights", {})
            )
            await eval_result.insert()
        
        # Calculate overall score
        if total_weight > 0:
            evaluation.overall_score = weighted_sum / total_weight
        else:
            evaluation.overall_score = sum(criterion_scores.values()) / len(criterion_scores) if criterion_scores else 0.0
        
        evaluation.criterion_scores = criterion_scores
        evaluation.status = 'completed'
        evaluation.session_status = 'completed'  # Mark session as completed
        evaluation.completed_at = datetime.utcnow()
        await evaluation.save()
        
        logger.info(f"Re-analysis {evaluation_id} completed successfully. Overall score: {evaluation.overall_score:.2f}")
        
    except Exception as e:
        logger.error(f"Re-analysis {evaluation_id} failed: {str(e)}", exc_info=True)
        
        try:
            evaluation = await DocumentEvaluation.get(evaluation_id)
            if evaluation:
                evaluation.status = 'failed'
                evaluation.error_message = str(e)
                await evaluation.save()
        except Exception:
            pass
        
        raise
    
    finally:
        await client.close()


@celery_app.task(bind=True, max_retries=3, acks_late=True)
def process_document_evaluation(self, evaluation_id: str):
    """
    Celery task wrapper to process document evaluation
    Runs async MongoDB operations in sync Celery context
    """
    logger.info(f"Task received: process_document_evaluation for evaluation_id={evaluation_id}")
    try:
        asyncio.run(_evaluate_documents_async(evaluation_id))
        logger.info(f"Task completed successfully for evaluation {evaluation_id}")
    except Exception as e:
        logger.error(f"Task {evaluation_id} failed: {str(e)}", exc_info=True)
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, max_retries=3, acks_late=True)
def reanalyze_document_evaluation(self, evaluation_id: str):
    """
    Celery task wrapper to re-analyze document evaluation using existing chunks
    Runs async MongoDB operations in sync Celery context
    """
    logger.info(f"Task received: reanalyze_document_evaluation for evaluation_id={evaluation_id}")
    try:
        asyncio.run(_reanalyze_evaluation_async(evaluation_id))
        logger.info(f"Re-analysis task completed successfully for evaluation {evaluation_id}")
    except Exception as e:
        logger.error(f"Re-analysis task {evaluation_id} failed: {str(e)}", exc_info=True)
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

