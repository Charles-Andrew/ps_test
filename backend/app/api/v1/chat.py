"""
Chat API endpoints for RAG
"""
from fastapi import APIRouter, HTTPException
from typing import List, Optional
from app.models import ChatSession, ChatMessage, KnowledgeBase
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionResponse,
    ChatSessionWithMessages,
    Citation
)
from app.services.rag_service import query_rag
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

DEFAULT_USER_ID = "default_user"


@router.post("/sessions/", response_model=ChatSessionResponse, status_code=201)
async def create_chat_session(session_data: ChatSessionCreate):
    """Create a new chat session"""
    # Verify knowledge base exists
    kb = await KnowledgeBase.get(session_data.kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    if kb.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    session = ChatSession(
        kb_id=session_data.kb_id,
        user_id=DEFAULT_USER_ID,
        title=session_data.title or "New Chat"
    )
    await session.insert()
    
    logger.info(f"Created chat session: {session.id}")
    return ChatSessionResponse.model_validate(session)


@router.get("/sessions/", response_model=List[ChatSessionResponse])
async def list_chat_sessions(
    kb_id: Optional[str] = None
):
    """List chat sessions"""
    query = ChatSession.find(ChatSession.user_id == DEFAULT_USER_ID)
    
    if kb_id:
        query = query.find(ChatSession.kb_id == kb_id)
    
    sessions = await query.sort(-ChatSession.updated_at).to_list()
    
    return [ChatSessionResponse.model_validate(session) for session in sessions]


@router.get("/sessions/{session_id}", response_model=ChatSessionWithMessages)
async def get_chat_session(session_id: str):
    """Get a chat session with all messages"""
    session = await ChatSession.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    
    if session.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get all messages
    messages = await ChatMessage.find(
        ChatMessage.session_id == session_id
    ).sort(ChatMessage.created_at).to_list()
    
    # Convert messages to response format
    message_responses = []
    for msg in messages:
        # Convert citations
        citations = []
        for chunk_id in msg.citations:
            # Fetch chunk for citation details
            from app.models import DocumentChunk
            chunk = await DocumentChunk.get(chunk_id)
            if chunk:
                citations.append(Citation(
                    chunk_id=chunk_id,
                    text=chunk.text[:200] + "..." if len(chunk.text) > 200 else chunk.text,
                    metadata=chunk.metadata
                ))
        
        message_responses.append(ChatResponse(
            message_id=msg.id,
            session_id=msg.session_id,
            role=msg.role,
            content=msg.content,
            citations=citations,
            created_at=msg.created_at
        ))
    
    response = ChatSessionWithMessages.model_validate(session)
    response.messages = message_responses
    
    return response


@router.post("/sessions/{session_id}/messages", response_model=ChatResponse, status_code=201)
async def send_message(session_id: str, chat_request: ChatRequest):
    """Send a message in a chat session"""
    session = await ChatSession.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    
    if session.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Verify knowledge base exists
    kb = await KnowledgeBase.get(session.kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    
    # Fetch recent conversation history (last 10 messages, excluding current)
    recent_messages = await ChatMessage.find(
        ChatMessage.session_id == session_id
    ).sort(-ChatMessage.created_at).limit(10).to_list()
    
    # Reverse to get chronological order
    recent_messages.reverse()
    
    # Format conversation history as dialogue
    conversation_history = ""
    if recent_messages:
        history_parts = []
        for msg in recent_messages:
            role_label = "User" if msg.role == "user" else "Assistant"
            history_parts.append(f"{role_label}: {msg.content}")
        conversation_history = "\n".join(history_parts)
    
    # Save user message
    user_message = ChatMessage(
        session_id=session_id,
        role="user",
        content=chat_request.message,
        citations=[]
    )
    await user_message.insert()
    
    # Update session title if this is the first message
    if not session.title or session.title == "New Chat":
        # Generate title from first message (truncate to 50 chars)
        session.title = chat_request.message[:50] + ("..." if len(chat_request.message) > 50 else "")
        session.updated_at = datetime.utcnow()
        await session.save()
    
    # Query RAG system with conversation history
    try:
        answer, citations = await query_rag(
            kb_id=session.kb_id,
            user_id=session.user_id,
            question=chat_request.message,
            conversation_history=conversation_history
        )
    except Exception as e:
        logger.error(f"RAG query failed: {e}", exc_info=True)
        answer = "I'm sorry, I encountered an error while processing your question. Please try again."
        citations = []
    
    # Extract chunk IDs from citations
    chunk_ids = [citation["chunk_id"] for citation in citations]
    
    # Save assistant message
    assistant_message = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=answer,
        citations=chunk_ids
    )
    await assistant_message.insert()
    
    # Update session timestamp
    session.updated_at = datetime.utcnow()
    await session.save()
    
    # Format citations for response
    citation_responses = []
    for citation in citations:
        citation_responses.append(Citation(
            chunk_id=citation["chunk_id"],
            text=citation["text"],
            metadata=citation.get("metadata", {})
        ))
    
    logger.info(f"Sent message in session {session_id}")
    
    return ChatResponse(
        message_id=assistant_message.id,
        session_id=session_id,
        role="assistant",
        content=answer,
        citations=citation_responses,
        created_at=assistant_message.created_at
    )


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_chat_session(session_id: str):
    """Delete a chat session and all its messages"""
    session = await ChatSession.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    
    if session.user_id != DEFAULT_USER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete all messages
    messages = await ChatMessage.find(
        ChatMessage.session_id == session_id
    ).to_list()
    
    for msg in messages:
        await msg.delete()
    
    # Delete session
    await session.delete()
    
    logger.info(f"Deleted chat session: {session_id}")
    return None

