'use client'

import { useState, useEffect, useRef } from 'react';
import { evaluationDocumentAPI, evaluationAPI } from '@/services/api';

export function useDocumentEvaluator() {
  const [docA, setDocA] = useState(null);
  const [docB, setDocB] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState(null);
  const pollingIntervalRef = useRef(null);
  const [isRestoring, setIsRestoring] = useState(true);

  // Load active evaluation and associated documents on mount
  useEffect(() => {
    const loadActiveEvaluation = async () => {
      try {
        // Try to get active evaluation (will create one if none exists)
        const response = await evaluationAPI.getActive();
        const activeEvaluation = response.data;
        
        setEvaluation(activeEvaluation);
        
        // Load documents if they exist
        if (activeEvaluation.doc_a_id) {
          try {
            const docAResponse = await evaluationDocumentAPI.get(activeEvaluation.doc_a_id);
            setDocA(docAResponse.data);
          } catch (err) {
            // If document not found (404), clear local state and refresh evaluation
            // Backend should have cleared the reference, but handle gracefully if not
            if (err.response?.status === 404) {
              setDocA(null);
              // Refresh evaluation to get updated state (backend should have cleared doc_a_id)
              try {
                const updatedEval = await evaluationAPI.get(activeEvaluation.id);
                setEvaluation(updatedEval.data);
                // If evaluation still has doc_a_id, clear it via API
                if (updatedEval.data.doc_a_id === activeEvaluation.doc_a_id) {
                  // Document was deleted but reference wasn't cleared, clear it now
                  await evaluationAPI.create({
                    doc_a_id: null,
                    doc_b_id: updatedEval.data.doc_b_id || null,
                  });
                  const finalEval = await evaluationAPI.get(activeEvaluation.id);
                  setEvaluation(finalEval.data);
                }
              } catch (refreshErr) {
                // Silently handle - evaluation might not exist anymore
              }
            }
            // Silently ignore other errors - document might be temporarily unavailable
          }
        }
        
        if (activeEvaluation.doc_b_id) {
          try {
            const docBResponse = await evaluationDocumentAPI.get(activeEvaluation.doc_b_id);
            setDocB(docBResponse.data);
          } catch (err) {
            // If document not found (404), clear local state and refresh evaluation
            // Backend should have cleared the reference, but handle gracefully if not
            if (err.response?.status === 404) {
              setDocB(null);
              // Refresh evaluation to get updated state (backend should have cleared doc_b_id)
              try {
                const updatedEval = await evaluationAPI.get(activeEvaluation.id);
                setEvaluation(updatedEval.data);
                // If evaluation still has doc_b_id, clear it via API
                if (updatedEval.data.doc_b_id === activeEvaluation.doc_b_id) {
                  // Document was deleted but reference wasn't cleared, clear it now
                  await evaluationAPI.create({
                    doc_a_id: updatedEval.data.doc_a_id || null,
                    doc_b_id: null,
                  });
                  const finalEval = await evaluationAPI.get(activeEvaluation.id);
                  setEvaluation(finalEval.data);
                }
              } catch (refreshErr) {
                // Silently handle - evaluation might not exist anymore
              }
            }
            // Silently ignore other errors - document might be temporarily unavailable
          }
        }
        
        console.log('Active evaluation loaded:', {
          id: activeEvaluation.id,
          doc_a_id: activeEvaluation.doc_a_id,
          doc_b_id: activeEvaluation.doc_b_id,
          status: activeEvaluation.status,
          session_status: activeEvaluation.session_status
        });
        
        // If evaluation is processing, start polling
        if (activeEvaluation.status === 'processing') {
          setProcessing(true);
        }
      } catch (err) {
        console.error('Failed to load active evaluation:', err);
        setError(err.response?.data?.error || err.message || 'Failed to load evaluation');
        // Still set isRestoring to false so the page can render
      } finally {
        setIsRestoring(false);
      }
    };

    loadActiveEvaluation();
  }, []);

  const uploadDocumentA = async (file) => {
    if (!evaluation) {
      throw new Error('Evaluation not initialized');
    }

    setLoading(true);
    setError(null);
    try {
      const response = await evaluationDocumentAPI.upload(file, 'a', evaluation.id);
      setDocA(response.data);
      // Refresh evaluation to get updated doc_a_id
      const evalResponse = await evaluationAPI.get(evaluation.id);
      setEvaluation(evalResponse.data);
      return response.data;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Upload failed';
      setError(errorMsg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const uploadDocumentB = async (file) => {
    if (!evaluation) {
      throw new Error('Evaluation not initialized');
    }

    setLoading(true);
    setError(null);
    try {
      const response = await evaluationDocumentAPI.upload(file, 'b', evaluation.id);
      setDocB(response.data);
      // Refresh evaluation to get updated doc_b_id
      const evalResponse = await evaluationAPI.get(evaluation.id);
      setEvaluation(evalResponse.data);
      return response.data;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Upload failed';
      setError(errorMsg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const createEvaluation = async () => {
    if (!docA || !docB) {
      throw new Error('Both documents must be uploaded');
    }

    if (!evaluation) {
      throw new Error('Evaluation not initialized');
    }

    setLoading(true);
    setError(null);
    setProcessing(true);
    try {
      // Use existing evaluation and trigger processing
      // The evaluation already has doc_a_id and doc_b_id linked
      const response = await evaluationAPI.create({
        doc_a_id: docA.id,
        doc_b_id: docB.id,
      });
      setEvaluation(response.data);
      
      return response.data;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Evaluation creation failed';
      setError(errorMsg);
      setProcessing(false);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const pollEvaluationStatus = async (evaluationId) => {
    try {
      const response = await evaluationAPI.get(evaluationId);
      const evalData = response.data;
      
      setEvaluation(evalData);
      
      if (evalData.status === 'completed' || evalData.status === 'failed') {
        if (pollingIntervalRef.current) {
          clearInterval(pollingIntervalRef.current);
          pollingIntervalRef.current = null;
        }
        setProcessing(false);
        
        // When evaluation completes, clear documents and evaluation
        // User can start a new evaluation
        setDocA(null);
        setDocB(null);
        setEvaluation(null);
        
        return true; // Done
      }
      
      return false; // Still processing
    } catch (err) {
      console.error('Error polling evaluation status:', err);
      return false;
    }
  };

  // Poll for evaluation status when processing
  useEffect(() => {
    if (processing && evaluation?.id) {
      // Poll immediately
      pollEvaluationStatus(evaluation.id);
      
      // Then poll every 2 seconds
      pollingIntervalRef.current = setInterval(() => {
        pollEvaluationStatus(evaluation.id);
      }, 2000);
      
      return () => {
        if (pollingIntervalRef.current) {
          clearInterval(pollingIntervalRef.current);
          pollingIntervalRef.current = null;
        }
      };
    }
  }, [processing, evaluation?.id]);

  // Clear state when evaluation status changes to completed/failed
  useEffect(() => {
    if (!isRestoring && evaluation?.status && (evaluation.status === 'completed' || evaluation.status === 'failed')) {
      // Clear documents and evaluation when completed
      setDocA(null);
      setDocB(null);
      setEvaluation(null);
    }
  }, [evaluation?.status, evaluation?.id, isRestoring]);

  const setDocumentA = (documentData) => {
    setDocA(documentData);
    setError(null);
  };

  const setDocumentB = (documentData) => {
    setDocB(documentData);
    setError(null);
  };

  const deleteDocumentA = async () => {
    if (!docA) {
      throw new Error('Document A is not uploaded');
    }

    setLoading(true);
    setError(null);
    try {
      await evaluationDocumentAPI.delete(docA.id);
      setDocA(null);
      
      // Update evaluation to remove doc_a_id reference
      if (evaluation) {
        const evalResponse = await evaluationAPI.get(evaluation.id);
        setEvaluation(evalResponse.data);
      }
      
      return true;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Failed to delete document A';
      setError(errorMsg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const deleteDocumentB = async () => {
    if (!docB) {
      throw new Error('Document B is not uploaded');
    }

    setLoading(true);
    setError(null);
    try {
      await evaluationDocumentAPI.delete(docB.id);
      setDocB(null);
      
      // Update evaluation to remove doc_b_id reference
      if (evaluation) {
        const evalResponse = await evaluationAPI.get(evaluation.id);
        setEvaluation(evalResponse.data);
      }
      
      return true;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Failed to delete document B';
      setError(errorMsg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const refreshEvaluation = async () => {
    if (!evaluation?.id) return;
    
    try {
      const response = await evaluationAPI.get(evaluation.id);
      const updatedEvaluation = response.data;
      setEvaluation(updatedEvaluation);
      
      // Reload documents if they exist
      if (updatedEvaluation.doc_a_id) {
        try {
          const docAResponse = await evaluationDocumentAPI.get(updatedEvaluation.doc_a_id);
          setDocA(docAResponse.data);
        } catch (err) {
          // If document not found, clear it
          if (err.response?.status === 404) {
            console.warn('Document A not found during refresh, clearing');
            setDocA(null);
            // Refresh evaluation again to get updated state
            const refreshedEval = await evaluationAPI.get(evaluation.id);
            setEvaluation(refreshedEval.data);
          } else {
            console.warn('Failed to reload document A:', err);
          }
        }
      } else {
        setDocA(null);
      }
      
      if (updatedEvaluation.doc_b_id) {
        try {
          const docBResponse = await evaluationDocumentAPI.get(updatedEvaluation.doc_b_id);
          setDocB(docBResponse.data);
        } catch (err) {
          // If document not found, clear it
          if (err.response?.status === 404) {
            console.warn('Document B not found during refresh, clearing');
            setDocB(null);
            // Refresh evaluation again to get updated state
            const refreshedEval = await evaluationAPI.get(evaluation.id);
            setEvaluation(refreshedEval.data);
          } else {
            console.warn('Failed to reload document B:', err);
          }
        }
      } else {
        setDocB(null);
      }
    } catch (err) {
      console.error('Failed to refresh evaluation:', err);
    }
  };

  const reset = async () => {
    // Clear local state
    setDocA(null);
    setDocB(null);
    setEvaluation(null);
    setError(null);
    setProcessing(false);
    
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
    
    // Create a new active evaluation
    try {
      const response = await evaluationAPI.create({
        doc_a_id: null,
        doc_b_id: null,
      });
      setEvaluation(response.data);
    } catch (err) {
      console.error('Failed to create new evaluation on reset:', err);
      setError(err.response?.data?.error || err.message || 'Failed to reset');
    }
  };

  return {
    docA,
    docB,
    evaluation,
    loading,
    processing,
    error,
    isRestoring,
    uploadDocumentA,
    uploadDocumentB,
    setDocumentA,
    setDocumentB,
    createEvaluation,
    deleteDocumentA,
    deleteDocumentB,
    refreshEvaluation,
    reset,
  };
}
