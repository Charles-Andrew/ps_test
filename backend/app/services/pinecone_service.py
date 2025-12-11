"""
Pinecone vector database service for RAG
Following Pinecone best practices from AGENTS.md:
- Use integrated embeddings (preferred) - Pinecone handles embedding automatically
- Always use namespaces for data isolation
- Always rerank search results for production
- Use upsert_records() and search() methods (not upsert/query)
- Batch size: 96 records for text (2MB limit)
"""
import logging
import os
import time
from typing import List, Dict, Optional, Any
from pinecone import Pinecone
from pinecone.exceptions import PineconeException
from app.config import settings

logger = logging.getLogger(__name__)

# Global Pinecone client
_pinecone_client: Optional[Pinecone] = None
_pinecone_index = None
_pinecone_index_doc_evaluator = None


def get_pinecone_client() -> Pinecone:
    """Get or create Pinecone client"""
    global _pinecone_client
    if _pinecone_client is None:
        api_key = os.getenv("PINECONE_API_KEY") or settings.PINECONE_API_KEY
        if not api_key:
            raise ValueError("PINECONE_API_KEY is not set in environment variables")
        _pinecone_client = Pinecone(api_key=api_key)
        logger.info("Initialized Pinecone client")
    return _pinecone_client


def get_pinecone_index(index_type: str = "rag"):
    """
    Get Pinecone index
    
    Args:
        index_type: "rag" for RAG index, "doc_evaluator" for document evaluator index
    
    ⚠️ IMPORTANT: Index creation should be done via CLI, not in application code.
    Use: pc index create -n <index-name> -m cosine -c aws -r us-east-1 --model llama-text-embed-v2 --field_map text=content
    """
    global _pinecone_index, _pinecone_index_doc_evaluator
    
    # Select which index to use
    if index_type == "doc_evaluator":
        if _pinecone_index_doc_evaluator is None:
            client = get_pinecone_client()
            index_name = settings.PINECONE_INDEX_NAME_DOC_EVALUATOR
            
            if not client.has_index(index_name):
                raise ValueError(
                    f"Index '{index_name}' does not exist. "
                    f"Please create it using the Pinecone CLI:\n"
                    f"pc index create -n {index_name} -m cosine -c aws -r us-east-1 "
                    f"--model llama-text-embed-v2 --field_map text=content"
                )
            
            logger.info(f"Using Pinecone index: {index_name}")
            _pinecone_index_doc_evaluator = client.Index(index_name)
        
        return _pinecone_index_doc_evaluator
    else:
        # Default to RAG index
        if _pinecone_index is None:
            client = get_pinecone_client()
            index_name = settings.PINECONE_INDEX_NAME_RAG
            
            if not client.has_index(index_name):
                raise ValueError(
                    f"Index '{index_name}' does not exist. "
                    f"Please create it using the Pinecone CLI:\n"
                    f"pc index create -n {index_name} -m cosine -c aws -r us-east-1 "
                    f"--model llama-text-embed-v2 --field_map text=content"
                )
            
            logger.info(f"Using Pinecone index: {index_name}")
            _pinecone_index = client.Index(index_name)
        
        return _pinecone_index


def get_namespace(user_id: str, kb_id: str) -> str:
    """Generate namespace for user and knowledge base (best practice: always use namespaces)"""
    return f"user_{user_id}_kb_{kb_id}"


def exponential_backoff_retry(func, max_retries=5):
    """
    Retry function with exponential backoff for transient errors (5xx, 429)
    Following Pinecone best practices for error handling
    """
    import asyncio
    
    for attempt in range(max_retries):
        try:
            return func()
        except PineconeException as e:
            status_code = getattr(e, 'status', None)
            
            # Only retry transient errors
            if status_code and (status_code >= 500 or status_code == 429):
                if attempt < max_retries - 1:
                    delay = min(2 ** attempt, 60)  # Exponential backoff, cap at 60s
                    logger.warning(f"Retry {attempt + 1}/{max_retries} after {delay}s (status: {status_code})")
                    time.sleep(delay)
                else:
                    raise
            else:
                raise  # Don't retry client errors (4xx except 429)


async def upsert_chunks(
    user_id: str,
    kb_id: str,
    chunks: List[Dict],
    embeddings: Optional[List[List[float]]] = None,
    index_type: str = "rag"
) -> None:
    """
    Upsert document chunks to Pinecone using integrated embeddings (best practice)
    
    Args:
        user_id: User ID
        kb_id: Knowledge base ID
        chunks: List of chunk dictionaries with:
            - '_id': Record ID (required)
            - 'text': Text content (required for integrated embeddings, matches field_map)
            - Additional metadata fields (flat structure only, no nested objects)
        embeddings: Optional - if provided, uses manual embeddings (not recommended)
                   If None, uses integrated embeddings (recommended)
        index_type: "rag" for RAG index, "doc_evaluator" for document evaluator index
    
    Best Practices:
    - Use integrated embeddings (set embeddings=None)
    - Always use namespaces for data isolation
    - Batch size: 96 records for text (2MB limit)
    - Metadata must be flat (no nested objects)
    """
    import asyncio
    
    index = get_pinecone_index(index_type)
    namespace = get_namespace(user_id, kb_id)
    
    # Prepare records for upsert
    # With integrated embeddings, we pass text content directly
    records = []
    for chunk in chunks:
        # Validate required fields
        if '_id' not in chunk:
            raise ValueError("Each chunk must have '_id' field")
        
        if embeddings is None:
            # Using integrated embeddings - text field is required (matches field_map text=content)
            if 'text' not in chunk and 'content' not in chunk:
                raise ValueError("Chunk must have 'text' or 'content' field when using integrated embeddings")
            
            # Prepare record with text content (Pinecone will generate embeddings)
            # Use 'text' field to match field_map configuration (text=content)
            # Also store 'content' explicitly for reranking compatibility
            text_content = chunk.get("text") or chunk.get("content")
            record = {
                "_id": chunk["_id"],
                "text": text_content,  # Must match field_map in index config (text=content)
                "content": text_content,  # Also store as 'content' for reranking (rank_fields expects this)
            }
            
            # Add metadata (must be flat, no nested objects)
            metadata = chunk.get("metadata", {})
            if metadata:
                # Flatten any nested structures
                for key, value in metadata.items():
                    if isinstance(value, (dict, list)) and not isinstance(value, str):
                        # Skip nested objects (Pinecone doesn't support them)
                        logger.warning(f"Skipping nested metadata field '{key}' - must be flat")
                    else:
                        record[key] = value
            
            records.append(record)
        else:
            # Manual embeddings (legacy support, not recommended)
            if len(chunks) != len(embeddings):
                raise ValueError(f"Chunks ({len(chunks)}) and embeddings ({len(embeddings)}) must have same length")
            
            # This would use the old upsert() method - not recommended
            logger.warning("Using manual embeddings - consider migrating to integrated embeddings")
            raise NotImplementedError("Manual embeddings not supported - use integrated embeddings instead")
    
    # Upsert in batches (96 records for text, 2MB limit)
    # Pinecone operations are synchronous, so run in executor
    loop = asyncio.get_event_loop()
    batch_size = 96  # Best practice: 96 records for text
    
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        
        def upsert_batch():
            return index.upsert_records(namespace, batch)
        
        # Retry with exponential backoff
        await loop.run_in_executor(
            None,
            lambda: exponential_backoff_retry(upsert_batch)
        )
        logger.info(f"Upserted batch {i//batch_size + 1} ({len(batch)} records) to namespace {namespace}")
        
        # Small delay to avoid rate limiting
        if i + batch_size < len(records):
            time.sleep(0.1)
    
    logger.info(f"Successfully upserted {len(records)} chunks to namespace {namespace}")
    
    # Wait for indexing (eventually consistent)
    time.sleep(2)  # Wait ~2-5s for vectors to be indexed


async def search(
    user_id: str,
    kb_id: str,
    query_text: str,
    top_k: int = 5,
    filter: Optional[Dict] = None,
    use_reranking: bool = True,
    index_type: str = "rag"
) -> List[Dict]:
    """
    Search Pinecone for similar chunks using semantic search with reranking (best practice)
    
    Args:
        user_id: User ID
        kb_id: Knowledge base ID
        query_text: Query text (for integrated embeddings)
        top_k: Number of results to return (after reranking)
        filter: Optional metadata filter (flat structure only)
        use_reranking: Whether to use reranking (recommended for production)
        index_type: "rag" for RAG index, "doc_evaluator" for document evaluator index
        
    Returns:
        List of matching chunks with scores and metadata
        
    Best Practices:
    - Always use reranking for production (use_reranking=True)
    - Use integrated embeddings (pass text, not vectors)
    - Get more candidates (top_k * 2) before reranking
    """
    import asyncio
    
    index = get_pinecone_index(index_type)
    namespace = get_namespace(user_id, kb_id)
    
    # Build query dict
    query_dict = {
        "top_k": top_k * 2 if use_reranking else top_k,  # Get more candidates for reranking
        "inputs": {
            "text": query_text  # Must match field_map in index config
        }
    }
    
    # Add filter if provided (only if it exists - don't set to None)
    if filter:
        query_dict["filter"] = filter
    
    # Add reranking (best practice for production)
    rerank_config = None
    if use_reranking:
        rerank_config = {
            "model": "bge-reranker-v2-m3",
            "top_n": top_k,
            "rank_fields": ["content"]  # Field to rerank on (mapped from 'text' via field_map)
        }
    
    # Pinecone operations are synchronous, so run in executor
    loop = asyncio.get_event_loop()
    
    def search_index():
        return index.search(
            namespace=namespace,
            query=query_dict,
            rerank=rerank_config
        )
    
    # Retry with exponential backoff
    # If reranking fails due to missing fields in some records, fall back to no reranking
    try:
        search_response = await loop.run_in_executor(
            None,
            lambda: exponential_backoff_retry(search_index)
        )
    except PineconeException as e:
        # Check if error is due to missing rank_fields
        error_msg = str(e).lower()
        if use_reranking and ("missing the specified keys in rank_fields" in error_msg or 
                              "rank_fields" in error_msg):
            logger.warning(
                f"Reranking failed due to missing fields in some records. "
                f"Falling back to search without reranking. Error: {e}"
            )
            # Retry without reranking
            rerank_config = None
            search_response = await loop.run_in_executor(
                None,
                lambda: exponential_backoff_retry(search_index)
            )
        else:
            raise
    
    # Parse results (with reranking, use dict-style access)
    results = []
    hits = search_response.get('result', {}).get('hits', [])
    
    for hit in hits:
        # Handle both dict and object-style access
        if isinstance(hit, dict):
            hit_id = hit.get('_id') or hit.get('id')
            score = hit.get('_score') or hit.get('score', 0.0)
            fields = hit.get('fields', {})
        else:
            # Object-style access (fallback)
            hit_id = getattr(hit, '_id', None) or getattr(hit, 'id', None)
            score = getattr(hit, '_score', None) or getattr(hit, 'score', 0.0)
            fields = getattr(hit, 'fields', {})
            if isinstance(fields, dict):
                pass  # Already dict
            else:
                # Convert to dict if needed
                fields = {k: getattr(fields, k, None) for k in dir(fields) if not k.startswith('_')}
        
        results.append({
            "id": hit_id,
            "score": float(score),
            "content": fields.get("content", ""),
            "metadata": {k: v for k, v in fields.items() if k != "content"}
        })
    
    logger.info(f"Search returned {len(results)} results from namespace {namespace} (reranking: {use_reranking})")
    return results


async def query(
    user_id: str,
    kb_id: str,
    query_text: str,
    top_k: int = 6,
    filter: Optional[Dict] = None,
    index_type: str = "rag"
) -> List[Dict]:
    """
    Legacy query method - redirects to search() with reranking
    
    ⚠️ Deprecated: Use search() instead for best practices
    """
    logger.warning("query() is deprecated - use search() instead")
    return await search(user_id, kb_id, query_text, top_k, filter, use_reranking=True, index_type=index_type)


async def delete_namespace(user_id: str, kb_id: str, index_type: str = "rag") -> None:
    """Delete all vectors in a namespace"""
    import asyncio
    
    index = get_pinecone_index(index_type)
    namespace = get_namespace(user_id, kb_id)
    
    loop = asyncio.get_event_loop()
    
    def delete_all():
        return index.delete(namespace=namespace, delete_all=True)
    
    await loop.run_in_executor(
        None,
        lambda: exponential_backoff_retry(delete_all)
    )
    logger.info(f"Deleted namespace: {namespace}")


async def delete_chunks(user_id: str, kb_id: str, chunk_ids: List[str], index_type: str = "rag") -> None:
    """Delete specific chunks from Pinecone"""
    import asyncio
    
    index = get_pinecone_index(index_type)
    namespace = get_namespace(user_id, kb_id)
    
    loop = asyncio.get_event_loop()
    
    def delete_ids():
        return index.delete(namespace=namespace, ids=chunk_ids)
    
    await loop.run_in_executor(
        None,
        lambda: exponential_backoff_retry(delete_ids)
    )
    logger.info(f"Deleted {len(chunk_ids)} chunks from namespace {namespace}")


async def get_namespace_stats(user_id: str, kb_id: str, index_type: str = "rag") -> Dict:
    """Get statistics for a namespace"""
    import asyncio
    
    index = get_pinecone_index(index_type)
    namespace = get_namespace(user_id, kb_id)
    
    loop = asyncio.get_event_loop()
    
    def get_stats():
        return index.describe_index_stats()
    
    stats = await loop.run_in_executor(
        None,
        lambda: exponential_backoff_retry(get_stats)
    )
    
    # Filter stats for this namespace
    # Handle both dict and object-style access
    if isinstance(stats, dict):
        namespaces = stats.get('namespaces', {})
        namespace_stats = namespaces.get(namespace, {})
        vector_count = namespace_stats.get('vector_count', 0)
    else:
        namespaces = getattr(stats, 'namespaces', {})
        namespace_stats = namespaces.get(namespace, {})
        vector_count = namespace_stats.get('vector_count', 0) if isinstance(namespace_stats, dict) else getattr(namespace_stats, 'vector_count', 0)
    
    return {
        "vector_count": vector_count,
        "namespace": namespace
    }

