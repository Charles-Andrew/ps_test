"""
Celery task for RAG document processing
Chunks documents, generates embeddings, and upserts to Pinecone
"""
from celery_app import app as celery_app
from pymongo import AsyncMongoClient
import asyncio
from app.config import settings
from app.models import (
    RAGDocument,
    DocumentChunk,
    KnowledgeBase
)
from app.database import resolve_mongodb_uri, init_beanie
from app.services.chunking_service import chunk_document
from app.services.pinecone_service import upsert_chunks
# Note: No longer using embedding_service - using Pinecone integrated embeddings instead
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


async def _process_rag_document_async(document_id: str):
    """
    Async function to process RAG document
    1. Extract text from PDF
    2. Chunk document
    3. Save chunks to database
    4. Upsert to Pinecone (using integrated embeddings - no manual embedding generation)
    """
    logger.info(f"Starting _process_rag_document_async for document_id={document_id}")
    
    # Resolve MongoDB URI
    resolved_uri = resolve_mongodb_uri(settings.MONGODB_URL)
    
    # Create MongoDB client
    client = AsyncMongoClient(resolved_uri)
    db = client[settings.DATABASE_NAME]
    
    try:
        # Initialize Beanie
        from beanie import init_beanie
        await init_beanie(
            database=db,
            document_models=[
                RAGDocument,
                DocumentChunk,
                KnowledgeBase
            ]
        )
        
        # Fetch document
        document = await RAGDocument.get(document_id)
        if not document:
            logger.error(f"RAGDocument {document_id} not found")
            return
        
        # Verify knowledge base exists
        kb = await KnowledgeBase.get(document.kb_id)
        if not kb:
            error_msg = f"Knowledge base {document.kb_id} not found"
            logger.error(error_msg)
            document.status = 'failed'
            document.error_message = error_msg
            await document.save()
            return
        
        # Update status to processing
        document.status = 'processing'
        await document.save()
        
        # Resolve file path
        if os.path.isabs(document.file_path):
            file_path = document.file_path
        else:
            file_path = os.path.join(settings.MEDIA_ROOT, document.file_path)
        
        file_path = os.path.normpath(file_path)
        
        # Validate file exists
        if not os.path.exists(file_path):
            error_msg = f"File not found: {file_path}"
            logger.error(error_msg)
            document.status = 'failed'
            document.error_message = error_msg
            await document.save()
            return
        
        logger.info(f"Processing document: {document.original_filename}")
        
        # 1. Extract text from PDF
        logger.info("Extracting text from PDF")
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
            
            if not full_text.strip():
                error_msg = "No text could be extracted from PDF"
                logger.error(error_msg)
                document.status = 'failed'
                document.error_message = error_msg
                await document.save()
                return
                
        except Exception as e:
            error_msg = f"Failed to extract text from PDF: {str(e)}"
            logger.error(error_msg)
            document.status = 'failed'
            document.error_message = error_msg
            await document.save()
            return
        
        logger.info(f"Extracted {len(full_text)} characters from PDF")
        
        # 2. Chunk document
        logger.info("Chunking document")
        try:
            metadata = {
                "document_id": document_id,
                "kb_id": document.kb_id,
                "filename": document.original_filename
            }
            chunks_data = await chunk_document(full_text, metadata)
            
            if not chunks_data:
                error_msg = "No chunks created from document"
                logger.error(error_msg)
                document.status = 'failed'
                document.error_message = error_msg
                await document.save()
                return
                
        except Exception as e:
            error_msg = f"Failed to chunk document: {str(e)}"
            logger.error(error_msg)
            document.status = 'failed'
            document.error_message = error_msg
            await document.save()
            return
        
        logger.info(f"Created {len(chunks_data)} chunks")
        
        # 3. Save chunks to database and prepare for Pinecone
        # Using integrated embeddings - no manual embedding generation needed
        logger.info("Saving chunks to database")
        chunk_objects = []
        pinecone_chunks = []
        
        for chunk_data in chunks_data:
            chunk = DocumentChunk(
                document_id=document_id,
                kb_id=document.kb_id,
                chunk_index=chunk_data["chunk_index"],
                text=chunk_data["text"],
                token_count=chunk_data["token_count"],
                metadata=chunk_data.get("metadata", {})
            )
            await chunk.insert()
            chunk_objects.append(chunk)
            
            # Prepare for Pinecone with integrated embeddings
            # Must include 'text' field to match field_map (text=content)
            # Metadata must be flat (no nested objects)
            flat_metadata = {
                "document_id": str(document_id),
                "kb_id": str(document.kb_id),
                "chunk_index": chunk.chunk_index,
            }
            # Add chunk metadata (flatten if needed)
            for key, value in chunk.metadata.items():
                if isinstance(value, (dict, list)) and not isinstance(value, str):
                    # Skip nested objects - Pinecone doesn't support them
                    logger.warning(f"Skipping nested metadata field '{key}' in chunk {chunk.id}")
                else:
                    flat_metadata[key] = value
            
            pinecone_chunks.append({
                "_id": str(chunk.id),  # Required field
                "text": chunk.text,  # Must match field_map in index config (text=content)
                "metadata": flat_metadata  # Flat metadata only
            })
        
        logger.info(f"Saved {len(chunk_objects)} chunks to database")
        
        # 4. Upsert to Pinecone with integrated embeddings
        logger.info("Upserting chunks to Pinecone (using integrated embeddings)")
        try:
            await upsert_chunks(
                document.user_id,
                document.kb_id,
                pinecone_chunks,
                embeddings=None  # None = use integrated embeddings (best practice)
            )
        except Exception as e:
            error_msg = f"Failed to upsert to Pinecone: {str(e)}"
            logger.error(error_msg)
            document.status = 'failed'
            document.error_message = error_msg
            await document.save()
            return
        
        # 6. Update document status
        document.status = 'completed'
        document.total_chunks = len(chunk_objects)
        await document.save()
        
        logger.info(f"Document {document_id} processed successfully with {len(chunk_objects)} chunks")
        
    except Exception as e:
        logger.error(f"Document {document_id} processing failed: {str(e)}", exc_info=True)
        
        try:
            document = await RAGDocument.get(document_id)
            if document:
                document.status = 'failed'
                document.error_message = str(e)
                await document.save()
        except Exception:
            pass
        
        raise
    
    finally:
        await client.close()


@celery_app.task(bind=True, max_retries=3, acks_late=True)
def process_rag_document(self, document_id: str):
    """
    Celery task wrapper to process RAG document
    Runs async MongoDB operations in sync Celery context
    """
    logger.info(f"Task received: process_rag_document for document_id={document_id}")
    try:
        asyncio.run(_process_rag_document_async(document_id))
        logger.info(f"Task completed successfully for document {document_id}")
    except Exception as e:
        logger.error(f"Task {document_id} failed: {str(e)}", exc_info=True)
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

