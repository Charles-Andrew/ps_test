"""
MongoDB database connection and Beanie initialization
Using PyMongo Async API (Motor is deprecated as of May 14, 2025)
"""
from pymongo import AsyncMongoClient
from beanie import init_beanie
from app.config import settings
from app.models import (
    Document, 
    ProcessedDocuments,
    KnowledgeBase,
    RAGDocument,
    DocumentChunk,
    EvaluationChunk,
    ChatSession,
    ChatMessage,
    EvaluationDocument,
    DocumentEvaluation,
    EvaluationResult
)
import logging
import dns.resolver
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode

logger = logging.getLogger(__name__)


def resolve_mongodb_uri(uri: str) -> str:
    """
    Resolve MongoDB URI, converting mongodb+srv:// to direct connection if needed.
    This bypasses pymongo's DNS resolution issues in WSL2 environments.
    
    Args:
        uri: MongoDB connection string (mongodb:// or mongodb+srv://)
        
    Returns:
        Resolved MongoDB connection string
    """
    if not uri.startswith("mongodb+srv://"):
        # Not an SRV connection, return as-is
        return uri
    
    try:
        # Parse the SRV URI
        parsed = urlparse(uri)
        cluster_domain = parsed.netloc.split('@')[-1]  # Get cluster domain after @
        
        # Resolve SRV record manually
        srv_record = f"_mongodb._tcp.{cluster_domain}"
        answers = dns.resolver.resolve(srv_record, 'SRV')
        
        # Build host list from SRV records
        hosts = [f"{str(rdata.target).rstrip('.')}:{rdata.port}" for rdata in answers]
        hosts_str = ','.join(hosts)
        
        # Reconstruct URI as direct connection
        # Extract credentials from original URI
        if '@' in parsed.netloc:
            credentials = parsed.netloc.split('@')[0]
            new_netloc = f"{credentials}@{hosts_str}"
        else:
            new_netloc = hosts_str
        
        # Parse query parameters and add required ones for Atlas
        query_params = parse_qs(parsed.query)
        query_params.setdefault('tls', ['true'])
        query_params.setdefault('authSource', ['admin'])
        query_params.setdefault('retryWrites', ['true'])
        query_params.setdefault('w', ['majority'])
        # appName and other params are already preserved in query_params
        
        new_query = urlencode(query_params, doseq=True)
        
        # Build new URI
        new_uri = urlunparse((
            'mongodb',  # scheme
            new_netloc,  # netloc
            parsed.path,  # path
            '',  # params
            new_query,  # query
            ''  # fragment
        ))
        
        logger.info(f"Resolved SRV connection to direct connection with {len(hosts)} server(s)")
        return new_uri
        
    except Exception as e:
        logger.warning(f"Failed to resolve SRV record, using original URI: {e}")
        return uri


async def init_db():
    """
    Initialize MongoDB connection and Beanie with document models
    Uses PyMongo Async API instead of deprecated Motor
    """
    # Resolve MongoDB URI (handles SRV DNS resolution for WSL2 compatibility)
    resolved_uri = resolve_mongodb_uri(settings.MONGODB_URL)
    
    # Create PyMongo Async client (works with both mongodb:// and mongodb+srv://)
    # PyMongo Async API provides better performance by using asyncio directly
    client = AsyncMongoClient(resolved_uri)
    
    # Send a ping to confirm a successful connection
    try:
        await client.admin.command('ping')
        logger.info("Successfully connected to MongoDB using PyMongo Async API!")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB: {e}")
        raise
    
    # Log the database name being used (helps debug configuration issues)
    db_name = settings.DATABASE_NAME
    logger.info(f"Using database name: {db_name}")
    
    # Initialize Beanie with document models
    # Beanie should work with AsyncMongoClient as it has a similar interface
    await init_beanie(
        database=client[db_name],
        document_models=[
            Document, 
            ProcessedDocuments,
            KnowledgeBase,
            RAGDocument,
            DocumentChunk,
            EvaluationChunk,
            ChatSession,
            ChatMessage,
            EvaluationDocument,
            DocumentEvaluation,
            EvaluationResult
        ]
    )
    
    logger.info(f"Initialized Beanie with database: {db_name}")
    
    return client


async def close_db(client: AsyncMongoClient):
    """
    Close MongoDB connection
    """
    client.close()

