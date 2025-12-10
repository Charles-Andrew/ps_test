"""
OpenAI embedding service for RAG
"""
import logging
from typing import List
from openai import OpenAI
from app.config import settings

logger = logging.getLogger(__name__)

# Global OpenAI client
_embedding_client: OpenAI = None


def get_embedding_client() -> OpenAI:
    """Get or create OpenAI client for embeddings"""
    global _embedding_client
    if _embedding_client is None:
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set in environment variables")
        _embedding_client = OpenAI(api_key=settings.OPENAI_API_KEY)
        logger.info("Initialized OpenAI embedding client")
    return _embedding_client


async def create_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Create embeddings for a list of texts
    
    Args:
        texts: List of text strings to embed
        
    Returns:
        List of embedding vectors (each is a list of floats)
    """
    if not texts:
        return []
    
    client = get_embedding_client()
    
    try:
        response = client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=texts,
            dimensions=settings.OPENAI_EMBEDDING_DIM
        )
        
        embeddings = [item.embedding for item in response.data]
        logger.info(f"Created {len(embeddings)} embeddings using {settings.OPENAI_EMBEDDING_MODEL}")
        
        return embeddings
        
    except Exception as e:
        logger.error(f"Error creating embeddings: {e}")
        raise

