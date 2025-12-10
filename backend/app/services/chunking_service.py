"""
Document chunking service for RAG
Implements semantic chunking with token-based fallback
"""
import logging
from typing import List, Dict
import tiktoken
from openai import OpenAI
from app.config import settings
from app.models import DocumentChunk

logger = logging.getLogger(__name__)

# Token limits
MAX_CHUNK_SIZE = 1000
FALLBACK_CHUNK_SIZE = 800
FALLBACK_OVERLAP = 200

# Global OpenAI client for semantic chunking
_chunking_client: OpenAI = None


def get_chunking_client() -> OpenAI:
    """Get or create OpenAI client for semantic chunking"""
    global _chunking_client
    if _chunking_client is None:
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set in environment variables")
        _chunking_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _chunking_client


def get_token_count(text: str, model: str = "gpt-4") -> int:
    """Get token count for text using tiktoken"""
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except Exception:
        # Fallback to cl100k_base encoding (used by GPT-4 and GPT-5)
        encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))


def chunk_document_fallback(text: str, metadata: Dict = None) -> List[Dict]:
    """
    Fallback chunking: 800 tokens with 200-token overlap
    
    Args:
        text: Document text to chunk
        metadata: Base metadata to include in each chunk
        
    Returns:
        List of chunk dictionaries
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    tokens = encoding.encode(text)
    
    chunks = []
    chunk_index = 0
    i = 0
    
    while i < len(tokens):
        # Take chunk_size tokens
        chunk_tokens = tokens[i:i + FALLBACK_CHUNK_SIZE]
        chunk_text = encoding.decode(chunk_tokens)
        
        chunk_metadata = (metadata or {}).copy()
        chunk_metadata["chunk_index"] = chunk_index
        chunk_metadata["chunk_method"] = "fallback"
        
        chunks.append({
            "text": chunk_text,
            "token_count": len(chunk_tokens),
            "metadata": chunk_metadata,
            "chunk_index": chunk_index
        })
        
        chunk_index += 1
        # Move forward by chunk_size - overlap
        i += FALLBACK_CHUNK_SIZE - FALLBACK_OVERLAP
    
    logger.info(f"Created {len(chunks)} chunks using fallback method")
    return chunks


async def chunk_document_semantic(text: str, metadata: Dict = None) -> List[Dict]:
    """
    Semantic chunking using GPT-5-mini to detect topic boundaries
    
    Args:
        text: Document text to chunk
        metadata: Base metadata to include in each chunk
        
    Returns:
        List of chunk dictionaries
    """
    # For now, implement a simplified semantic chunking
    # In production, this would use GPT-5-mini to identify topic boundaries
    # For MVP, we'll use paragraph-based chunking with token limits
    
    # Split by paragraphs (double newlines)
    paragraphs = text.split("\n\n")
    
    chunks = []
    current_chunk = []
    current_tokens = 0
    chunk_index = 0
    
    for para in paragraphs:
        para_tokens = get_token_count(para)
        
        # If paragraph itself is too large, split it
        if para_tokens > MAX_CHUNK_SIZE:
            # Use fallback for this paragraph
            para_chunks = chunk_document_fallback(para, metadata)
            for pc in para_chunks:
                pc["chunk_index"] = chunk_index
                chunks.append(pc)
                chunk_index += 1
            continue
        
        # If adding this paragraph would exceed limit, finalize current chunk
        if current_tokens + para_tokens > MAX_CHUNK_SIZE and current_chunk:
            chunk_text = "\n\n".join(current_chunk)
            chunk_metadata = (metadata or {}).copy()
            chunk_metadata["chunk_index"] = chunk_index
            chunk_metadata["chunk_method"] = "semantic"
            
            chunks.append({
                "text": chunk_text,
                "token_count": current_tokens,
                "metadata": chunk_metadata,
                "chunk_index": chunk_index
            })
            
            # Start new chunk with overlap (last paragraph)
            current_chunk = [current_chunk[-1]] if current_chunk else []
            current_tokens = get_token_count(current_chunk[0]) if current_chunk else 0
            chunk_index += 1
        
        # Add paragraph to current chunk
        current_chunk.append(para)
        current_tokens += para_tokens
    
    # Add final chunk
    if current_chunk:
        chunk_text = "\n\n".join(current_chunk)
        chunk_metadata = (metadata or {}).copy()
        chunk_metadata["chunk_index"] = chunk_index
        chunk_metadata["chunk_method"] = "semantic"
        
        chunks.append({
            "text": chunk_text,
            "token_count": current_tokens,
            "metadata": chunk_metadata,
            "chunk_index": chunk_index
        })
    
    logger.info(f"Created {len(chunks)} chunks using semantic method")
    return chunks


async def chunk_document(text: str, metadata: Dict = None) -> List[Dict]:
    """
    Chunk document using semantic chunking with fallback
    
    Args:
        text: Document text to chunk
        metadata: Base metadata to include in each chunk
        
    Returns:
        List of chunk dictionaries with text, token_count, metadata, chunk_index
    """
    if not text or not text.strip():
        return []
    
    try:
        # Try semantic chunking first
        chunks = await chunk_document_semantic(text, metadata)
        
        # Validate chunks don't exceed max size
        for chunk in chunks:
            if chunk["token_count"] > MAX_CHUNK_SIZE:
                logger.warning(f"Chunk {chunk['chunk_index']} exceeds max size, using fallback")
                return chunk_document_fallback(text, metadata)
        
        return chunks
        
    except Exception as e:
        logger.warning(f"Semantic chunking failed: {e}, using fallback")
        return chunk_document_fallback(text, metadata)

