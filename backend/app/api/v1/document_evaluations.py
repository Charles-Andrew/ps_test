"""
Document evaluation API endpoints
"""
from fastapi import APIRouter, HTTPException
from typing import List, Optional
from app.models import EvaluationDocument, DocumentEvaluation, EvaluationResult, EvaluationChunk
from app.schemas import (
    DocumentEvaluationCreate,
    DocumentEvaluationResponse,
    EvaluationResultResponse
)
from app.tasks.document_evaluation import process_document_evaluation, reanalyze_document_evaluation
from app.services.pinecone_service import delete_namespace
from app.config import settings
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/document-evaluations", tags=["document-evaluations"])


@router.get("/active", response_model=DocumentEvaluationResponse)
async def get_active_evaluation():
    """Get the active evaluation for default_user, create one if none exists"""
    # Find most recent active evaluation for default_user
    evaluations = await DocumentEvaluation.find(
        DocumentEvaluation.user_id == "default_user",
        DocumentEvaluation.session_status == "active"
    ).sort(-DocumentEvaluation.created_at).limit(1).to_list()
    
    if not evaluations:
        # No active evaluation found, create a new one
        evaluation = DocumentEvaluation(
            doc_a_id=None,
            doc_b_id=None,
            user_id="default_user",
            status='pending',
            session_status='active'
        )
        await evaluation.insert()
    else:
        evaluation = evaluations[0]
    
    # Fetch results
    results = await EvaluationResult.find({'evaluation_id': evaluation.id}).to_list()
    
    response = DocumentEvaluationResponse.model_validate(evaluation)
    response.results = [EvaluationResultResponse.model_validate(r) for r in results]
    
    return response


@router.post("/", response_model=DocumentEvaluationResponse, status_code=201)
async def create_evaluation(evaluation_data: DocumentEvaluationCreate):
    """Create a new document evaluation job or return existing active one"""
    user_id = "default_user"
    
    doc_a_id = evaluation_data.doc_a_id
    doc_b_id = evaluation_data.doc_b_id
    
    # Check if active evaluation exists for default_user
    existing_evaluations = await DocumentEvaluation.find(
        DocumentEvaluation.user_id == user_id,
        DocumentEvaluation.session_status == "active"
    ).sort(-DocumentEvaluation.created_at).limit(1).to_list()
    
    existing_evaluation = existing_evaluations[0] if existing_evaluations else None
    
    if existing_evaluation:
        # If documents are provided, update the existing evaluation
        if doc_a_id or doc_b_id:
            # Validate documents exist if provided
            if doc_a_id:
                doc_a = await EvaluationDocument.get(doc_a_id)
                if not doc_a:
                    raise HTTPException(status_code=404, detail="Document A not found")
                existing_evaluation.doc_a_id = doc_a_id
            
            if doc_b_id:
                doc_b = await EvaluationDocument.get(doc_b_id)
                if not doc_b:
                    raise HTTPException(status_code=404, detail="Document B not found")
                existing_evaluation.doc_b_id = doc_b_id
            
            await existing_evaluation.save()
        
        # If both documents are now present and evaluation is not already processing/completed, start processing
        if existing_evaluation.doc_a_id and existing_evaluation.doc_b_id:
            if existing_evaluation.status not in ['processing', 'completed']:
                try:
                    process_document_evaluation.delay(existing_evaluation.id)
                    logger.info(f"Started evaluation task for {existing_evaluation.id}")
                    existing_evaluation.status = 'pending'  # Will be set to processing by task
                    await existing_evaluation.save()
                except Exception as e:
                    logger.error(f"Failed to start evaluation task: {e}", exc_info=True)
                    existing_evaluation.status = 'failed'
                    existing_evaluation.error_message = f"Failed to start processing: {str(e)}"
                    await existing_evaluation.save()
                    raise HTTPException(status_code=500, detail=f"Failed to start evaluation: {str(e)}")
        
        # Fetch results to include in response
        results = await EvaluationResult.find({'evaluation_id': existing_evaluation.id}).to_list()
        response = DocumentEvaluationResponse.model_validate(existing_evaluation)
        response.results = [EvaluationResultResponse.model_validate(r) for r in results]
        return response
    
    # No existing evaluation, create new one
    # If documents are provided, validate they exist
    if doc_a_id:
        doc_a = await EvaluationDocument.get(doc_a_id)
        if not doc_a:
            raise HTTPException(status_code=404, detail="Document A not found")
    
    if doc_b_id:
        doc_b = await EvaluationDocument.get(doc_b_id)
        if not doc_b:
            raise HTTPException(status_code=404, detail="Document B not found")
    
    # Create evaluation (can be created without documents initially)
    evaluation = DocumentEvaluation(
        doc_a_id=doc_a_id,
        doc_b_id=doc_b_id,
        user_id=user_id,
        status='pending',
        session_status='active'
    )
    await evaluation.insert()
    
    # Only start processing if both documents are provided
    if doc_a_id and doc_b_id:
        try:
            process_document_evaluation.delay(evaluation.id)
            logger.info(f"Started evaluation task for {evaluation.id}")
        except Exception as e:
            logger.error(f"Failed to start evaluation task: {e}", exc_info=True)
            evaluation.status = 'failed'
            evaluation.error_message = f"Failed to start processing: {str(e)}"
            await evaluation.save()
            raise HTTPException(status_code=500, detail=f"Failed to start evaluation: {str(e)}")
    
    # Fetch results to include in response
    results = await EvaluationResult.find({'evaluation_id': evaluation.id}).to_list()
    
    response = DocumentEvaluationResponse.model_validate(evaluation)
    response.results = [EvaluationResultResponse.model_validate(r) for r in results]
    
    return response


@router.get("/", response_model=List[DocumentEvaluationResponse])
async def list_evaluations(skip: int = 0, limit: int = 100):
    """List all document evaluations with pagination"""
    evaluations = await DocumentEvaluation.find_all().sort(-DocumentEvaluation.created_at).skip(skip).limit(limit).to_list()
    
    # Fetch results for each evaluation
    response_list = []
    for eval in evaluations:
        results = await EvaluationResult.find({'evaluation_id': eval.id}).to_list()
        response = DocumentEvaluationResponse.model_validate(eval)
        response.results = [EvaluationResultResponse.model_validate(r) for r in results]
        response_list.append(response)
    
    return response_list


@router.get("/{evaluation_id}", response_model=DocumentEvaluationResponse)
async def get_evaluation(evaluation_id: str):
    """Get a specific document evaluation with results"""
    evaluation = await DocumentEvaluation.get(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    # Fetch results
    results = await EvaluationResult.find({'evaluation_id': evaluation_id}).to_list()
    
    response = DocumentEvaluationResponse.model_validate(evaluation)
    response.results = [EvaluationResultResponse.model_validate(r) for r in results]
    
    return response


@router.get("/{evaluation_id}/criteria", response_model=dict)
async def get_evaluation_criteria(evaluation_id: str):
    """Get extracted criteria from an evaluation"""
    evaluation = await DocumentEvaluation.get(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    return {
        "service_needs": evaluation.service_needs,
        "evaluation_criteria": evaluation.evaluation_criteria
    }


@router.post("/{evaluation_id}/retry", response_model=DocumentEvaluationResponse)
async def retry_evaluation(evaluation_id: str):
    """Retry/reprocess a failed or completed evaluation"""
    evaluation = await DocumentEvaluation.get(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    # Delete existing results to start fresh
    results = await EvaluationResult.find({'evaluation_id': evaluation_id}).to_list()
    for result in results:
        await result.delete()
    logger.info(f"Deleted {len(results)} existing results for evaluation {evaluation_id}")
    
    # Reset evaluation status
    evaluation.status = 'pending'
    evaluation.error_message = ""
    evaluation.overall_score = None
    evaluation.criterion_scores = {}
    evaluation.completed_at = None
    await evaluation.save()
    
    # Start async processing
    try:
        process_document_evaluation.delay(evaluation.id)
        logger.info(f"Retried evaluation task for {evaluation.id}")
    except Exception as e:
        logger.error(f"Failed to retry evaluation task: {e}", exc_info=True)
        evaluation.status = 'failed'
        evaluation.error_message = f"Failed to start processing: {str(e)}"
        await evaluation.save()
        raise HTTPException(status_code=500, detail=f"Failed to retry evaluation: {str(e)}")
    
    # Fetch results to include in response (will be empty initially)
    results = await EvaluationResult.find({'evaluation_id': evaluation.id}).to_list()
    
    response = DocumentEvaluationResponse.model_validate(evaluation)
    response.results = [EvaluationResultResponse.model_validate(r) for r in results]
    
    return response


@router.post("/{evaluation_id}/reanalyze", response_model=DocumentEvaluationResponse)
async def reanalyze_evaluation(evaluation_id: str):
    """
    Re-analyze an evaluation using existing chunks (skips chunking and storing in Pinecone)
    This endpoint is faster than retry as it reuses existing chunks and only re-runs the analysis/scoring.
    """
    evaluation = await DocumentEvaluation.get(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    # Check if chunks exist
    chunks = await EvaluationChunk.find({'evaluation_id': evaluation_id}).to_list()
    
    if not chunks:
        raise HTTPException(
            status_code=400, 
            detail="No existing chunks found for this evaluation. Please run full evaluation first or use /retry endpoint."
        )
    
    # Delete existing results to start fresh
    results = await EvaluationResult.find({'evaluation_id': evaluation_id}).to_list()
    for result in results:
        await result.delete()
    logger.info(f"Deleted {len(results)} existing results for re-analysis {evaluation_id}")
    
    # Reset evaluation status (but keep service_needs and evaluation_criteria if they exist)
    evaluation.status = 'pending'
    evaluation.error_message = ""
    evaluation.overall_score = None
    evaluation.criterion_scores = {}
    evaluation.completed_at = None
    await evaluation.save()
    
    # Start async processing
    try:
        reanalyze_document_evaluation.delay(evaluation.id)
        logger.info(f"Started re-analysis task for {evaluation.id}")
    except Exception as e:
        logger.error(f"Failed to start re-analysis task: {e}", exc_info=True)
        evaluation.status = 'failed'
        evaluation.error_message = f"Failed to start processing: {str(e)}"
        await evaluation.save()
        raise HTTPException(status_code=500, detail=f"Failed to start re-analysis: {str(e)}")
    
    # Fetch results to include in response (will be empty initially)
    results = await EvaluationResult.find({'evaluation_id': evaluation.id}).to_list()
    
    response = DocumentEvaluationResponse.model_validate(evaluation)
    response.results = [EvaluationResultResponse.model_validate(r) for r in results]
    
    return response


@router.delete("/{evaluation_id}", status_code=204)
async def delete_evaluation(evaluation_id: str):
    """Delete a document evaluation and all associated results, Pinecone data, chunks, documents, and files"""
    evaluation = await DocumentEvaluation.get(evaluation_id)
    if not evaluation:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    
    # Get document IDs before deleting evaluation (may be None)
    doc_a_id = evaluation.doc_a_id
    doc_b_id = evaluation.doc_b_id
    
    # Delete all evaluation results
    results = await EvaluationResult.find({'evaluation_id': evaluation_id}).to_list()
    for result in results:
        await result.delete()
    logger.info(f"Deleted {len(results)} evaluation results for evaluation {evaluation_id}")
    
    # Delete EvaluationChunk records related to this evaluation (if any)
    chunks = await EvaluationChunk.find({'evaluation_id': evaluation_id}).to_list()
    for chunk in chunks:
        await chunk.delete()
    if chunks:
        logger.info(f"Deleted {len(chunks)} evaluation chunks for evaluation {evaluation_id}")
    
    # Delete Pinecone namespace
    try:
        kb_id = f"eval_{evaluation_id}"  # Pinecone namespace uses eval_ prefix
        await delete_namespace(
            user_id=evaluation.user_id,
            kb_id=kb_id,
            index_type="doc_evaluator"
        )
        logger.info(f"Deleted Pinecone namespace for evaluation {evaluation_id}")
    except Exception as e:
        # Log error but don't fail the deletion - Pinecone cleanup is best effort
        logger.warning(f"Failed to delete Pinecone namespace for evaluation {evaluation_id}: {e}")
    
    # Delete evaluation record
    await evaluation.delete()
    logger.info(f"Deleted evaluation {evaluation_id}")
    
    # Delete EvaluationDocument records and their files (only if they exist)
    for doc_id in [doc_a_id, doc_b_id]:
        if doc_id:  # Only process if doc_id is not None
            doc = await EvaluationDocument.get(doc_id)
            if doc:
                # Delete the file from disk
                if doc.file_path:
                    file_path = os.path.join(settings.MEDIA_ROOT, doc.file_path)
                    if os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                            logger.info(f"Deleted evaluation document file: {file_path}")
                        except OSError as e:
                            logger.warning(f"Failed to delete evaluation document file {file_path}: {e}")
                            # Continue even if file deletion fails
                
                # Delete the document record
                await doc.delete()
                logger.info(f"Deleted evaluation document {doc_id}")
    
    return None

