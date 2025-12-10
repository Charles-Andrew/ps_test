"""
Knowledge Base API endpoints
"""
from fastapi import APIRouter, HTTPException
from typing import List
from app.models import KnowledgeBase, RAGDocument, DocumentChunk, ChatSession, ChatMessage
from app.schemas import KnowledgeBaseCreate, KnowledgeBaseResponse
from app.services.pinecone_service import delete_namespace, delete_chunks, get_namespace_stats
from app.config import settings
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/knowledge-bases", tags=["knowledge-bases"])

# Placeholder user ID until auth is implemented
DEFAULT_USER_ID = "default_user"


@router.post("/", response_model=KnowledgeBaseResponse, status_code=201)
async def create_knowledge_base(kb_data: KnowledgeBaseCreate):
    """Create a new knowledge base"""
    kb = KnowledgeBase(
        user_id=DEFAULT_USER_ID,
        name=kb_data.name,
        description=kb_data.description
    )
    await kb.insert()
    logger.info(f"Created knowledge base: {kb.id}")
    return KnowledgeBaseResponse.model_validate(kb)


@router.get("/", response_model=List[KnowledgeBaseResponse])
async def list_knowledge_bases():
    """List all knowledge bases for the user"""
    kbs = await KnowledgeBase.find(
        KnowledgeBase.user_id == DEFAULT_USER_ID
    ).sort(-KnowledgeBase.created_at).to_list()
    
    return [KnowledgeBaseResponse.model_validate(kb) for kb in kbs]


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
async def get_knowledge_base(kb_id: str):
    """Get a specific knowledge base"""
    kb = await KnowledgeBase.get(kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    # Verify ownership
    if kb.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return KnowledgeBaseResponse.model_validate(kb)


@router.put("/{kb_id}", response_model=KnowledgeBaseResponse)
async def update_knowledge_base(kb_id: str, kb_data: KnowledgeBaseCreate):
    """Update a knowledge base"""
    kb = await KnowledgeBase.get(kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    # Verify ownership
    if kb.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    kb.name = kb_data.name
    kb.description = kb_data.description
    kb.updated_at = datetime.utcnow()
    await kb.save()
    
    logger.info(f"Updated knowledge base: {kb_id}")
    return KnowledgeBaseResponse.model_validate(kb)


@router.delete("/{kb_id}", status_code=204)
async def delete_knowledge_base(kb_id: str):
    """Delete a knowledge base and all associated data"""
    kb = await KnowledgeBase.get(kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    # Verify ownership
    if kb.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete all associated documents
    documents = await RAGDocument.find(
        RAGDocument.kb_id == kb_id
    ).to_list()
    
    for doc in documents:
        # Delete chunks from database
        chunks = await DocumentChunk.find(
            DocumentChunk.document_id == doc.id
        ).to_list()
        
        # Delete chunks from Pinecone
        chunk_ids = [chunk.id for chunk in chunks]
        if chunk_ids:
            try:
                await delete_chunks(doc.user_id, doc.kb_id, chunk_ids)
            except Exception as e:
                logger.warning(f"Failed to delete chunks from Pinecone for document {doc.id}: {e}")
        
        # Delete chunks from database
        for chunk in chunks:
            await chunk.delete()
        
        # Delete uploaded file
        if doc.file_path:
            file_path = os.path.join(settings.MEDIA_ROOT, doc.file_path)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted file: {file_path}")
                except OSError as e:
                    logger.warning(f"Failed to delete file {file_path}: {e}")
        
        # Delete document record
        await doc.delete()
    
    # Delete chat sessions
    sessions = await ChatSession.find(
        ChatSession.kb_id == kb_id
    ).to_list()
    
    for session in sessions:
        # Delete messages
        messages = await ChatMessage.find(
            ChatMessage.session_id == session.id
        ).to_list()
        for msg in messages:
            await msg.delete()
        
        await session.delete()
    
    # Delete Pinecone namespace
    try:
        await delete_namespace(kb.user_id, kb_id)
    except Exception as e:
        logger.warning(f"Failed to delete Pinecone namespace: {e}")
    
    # Delete knowledge base
    await kb.delete()
    
    logger.info(f"Deleted knowledge base: {kb_id}")
    return None

