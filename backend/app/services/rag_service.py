"""
DSPy RAG service for querying knowledge bases
"""
import logging
from typing import List, Tuple, Dict
import dspy
from openai import OpenAI
from app.config import settings
from app.services.pinecone_service import search as pinecone_search, get_namespace
from app.models import DocumentChunk

logger = logging.getLogger(__name__)

# Global DSPy LM
_dspy_lm = None


def get_dspy_lm():
    """Get or create DSPy language model"""
    global _dspy_lm
    if _dspy_lm is None:
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set in environment variables")
        
        # Initialize DSPy with OpenAI using the new LM API
        # Model format: "openai/{model_name}"
        # Note: OpenAI reasoning models (like gpt-5) require temperature=1.0 and max_tokens>=16000
        model_name = f"openai/{settings.OPENAI_MODEL}"
        _dspy_lm = dspy.LM(
            model=model_name,
            api_key=settings.OPENAI_API_KEY,
            temperature=1.0,  # Required for reasoning models
            max_tokens=16000
        )
        dspy.configure(lm=_dspy_lm)
        logger.info(f"Initialized DSPy with {model_name}")
    
    return _dspy_lm


class OptimizedRAG(dspy.Module):
    """Optimized RAG module using Chain of Thought with document identification support"""
    
    def __init__(self, num_passages=6):
        super().__init__()
        self.num_passages = num_passages
        # Chain of Thought signature for better reasoning
        self.generate = dspy.ChainOfThought("context, question -> reasoning, answer")
    
    def forward(self, context: str, question: str, conversation_history: str = ""):
        """Generate answer from context and question"""
        # Build enhanced prompt with instructions
        enhanced_context = ""
        
        if conversation_history:
            enhanced_context += f"Previous conversation:\n{conversation_history}\n\n"
        
        enhanced_context += "Document sources:\n" + context
        
        # Add instructions for document identification queries
        instructions = "\n\nIMPORTANT INSTRUCTIONS:\n"
        instructions += "- When the user asks 'Where did we last do [service name]' or similar questions about locating services, "
        instructions += "you MUST identify which document (by filename) contains that service.\n"
        instructions += "- Always mention the document filename when answering location-based questions.\n"
        instructions += "- If a service is mentioned in multiple documents, list all relevant documents.\n"
        instructions += "- Be specific and clear about which document contains the information.\n"
        
        full_context = enhanced_context + instructions
        
        prediction = self.generate(context=full_context, question=question)
        return prediction.answer


async def retrieve_passages(user_id: str, kb_id: str, question: str, k: int = 6) -> List[Dict]:
    """
    Retrieve relevant passages from Pinecone using semantic search with reranking (best practice)
    
    Uses integrated embeddings - passes text directly, no manual embedding generation needed
    """
    # Search Pinecone with text query (integrated embeddings + reranking)
    results = await pinecone_search(
        user_id,
        kb_id,
        question,  # Pass text directly - Pinecone handles embedding
        top_k=k,
        use_reranking=True  # Best practice: always rerank for production
    )
    
    # Format as passages for DSPy
    passages = []
    for result in results:
        # Use content from search result (already includes text)
        content = result.get("content", "")
        
        # Fallback: fetch from database if content not in result
        if not content:
            chunk = await DocumentChunk.get(result["id"])
            if chunk:
                content = chunk.text
        
        if content:
            passages.append({
                "id": result["id"],
                "text": content,
                "score": result["score"],
                "metadata": result.get("metadata", {})
            })
    
    return passages


async def query_rag(
    kb_id: str,
    user_id: str,
    question: str,
    num_passages: int = 6,
    conversation_history: str = ""
) -> Tuple[str, List[Dict]]:
    """
    Query RAG system and return answer with citations
    
    Args:
        kb_id: Knowledge base ID
        user_id: User ID
        question: User question
        num_passages: Number of passages to retrieve
        conversation_history: Previous conversation messages formatted as dialogue
        
    Returns:
        Tuple of (answer, citations) where citations is list of chunk info
    """
    # Initialize DSPy if not already done
    get_dspy_lm()
    
    # Retrieve relevant passages
    passages = await retrieve_passages(user_id, kb_id, question, k=num_passages)
    
    if not passages:
        return "I couldn't find any relevant information in the knowledge base to answer your question.", []
    
    # Format context from passages with document filenames
    context_parts = []
    for i, passage in enumerate(passages, 1):
        metadata = passage.get("metadata", {})
        filename = metadata.get("filename", "Unknown document")
        
        # Format: Source [N] (from: filename): text content
        context_parts.append(f"Source [{i}] (from: {filename}):\n{passage['text']}")
    
    context = "\n\n".join(context_parts)
    
    # Generate answer using DSPy
    rag_module = OptimizedRAG(num_passages=num_passages)
    answer = rag_module(context=context, question=question, conversation_history=conversation_history)
    
    # Prepare citations
    citations = []
    for passage in passages:
        citations.append({
            "chunk_id": passage["id"],
            "text": passage["text"][:200] + "..." if len(passage["text"]) > 200 else passage["text"],
            "metadata": passage.get("metadata", {}),
            "score": passage.get("score", 0.0)
        })
    
    logger.info(f"Generated answer for question in KB {kb_id} with {len(citations)} citations")
    
    return answer, citations

