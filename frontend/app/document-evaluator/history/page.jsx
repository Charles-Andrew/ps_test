'use client'

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { evaluationAPI } from '@/services/api';
import EvaluationResults from '@/components/EvaluationResults';
import ConfirmationModal from '@/components/ConfirmationModal';
import { 
  FileText, 
  ArrowLeft, 
  Loader2, 
  CheckCircle2, 
  AlertCircle, 
  Clock,
  ChevronDown,
  ChevronUp,
  TrendingUp,
  RefreshCw,
  Trash2
} from 'lucide-react';

export default function EvaluationHistory() {
  const router = useRouter();
  const [evaluations, setEvaluations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState({});
  const [retryingId, setRetryingId] = useState(null);
  const [reanalyzingId, setReanalyzingId] = useState(null);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const pollingIntervalsRef = useRef({});

  useEffect(() => {
    loadEvaluations();
    
    // Cleanup polling intervals on unmount
    return () => {
      Object.values(pollingIntervalsRef.current).forEach(interval => {
        clearInterval(interval);
      });
      pollingIntervalsRef.current = {};
    };
  }, []);

  const loadEvaluations = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await evaluationAPI.list(0, 100);
      setEvaluations(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to load evaluations');
      console.error('Error loading evaluations:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadEvaluationDetails = async (evaluationId) => {
    if (loadingDetails[evaluationId]) return;
    
    setLoadingDetails(prev => ({ ...prev, [evaluationId]: true }));
    try {
      const response = await evaluationAPI.get(evaluationId);
      // Update the evaluation in the list with full details
      setEvaluations(prev => 
        prev.map(evaluation => evaluation.id === evaluationId ? response.data : evaluation)
      );
    } catch (err) {
      console.error('Error loading evaluation details:', err);
    } finally {
      setLoadingDetails(prev => ({ ...prev, [evaluationId]: false }));
    }
  };

  const toggleExpanded = async (evaluationId) => {
    if (expandedId === evaluationId) {
      setExpandedId(null);
    } else {
      setExpandedId(evaluationId);
      // Load full details if not already loaded
      const evaluation = evaluations.find(e => e.id === evaluationId);
      if (evaluation && (!evaluation.results || evaluation.results.length === 0)) {
        await loadEvaluationDetails(evaluationId);
      }
    }
  };

  const retryEvaluation = async (evaluationId) => {
    setRetryingId(evaluationId);
    setError(null);
    try {
      const response = await evaluationAPI.retry(evaluationId);
      // Update the evaluation in the list
      setEvaluations(prev => 
        prev.map(evaluation => evaluation.id === evaluationId ? response.data : evaluation)
      );
      // Expand to show processing status
      setExpandedId(evaluationId);
      // Start polling for status updates
      const pollInterval = setInterval(async () => {
        try {
          const statusResponse = await evaluationAPI.get(evaluationId);
          const evalData = statusResponse.data;
          setEvaluations(prev => 
            prev.map(evaluation => evaluation.id === evaluationId ? evalData : evaluation)
          );
          if (evalData.status === 'completed' || evalData.status === 'failed') {
            clearInterval(pollInterval);
            setRetryingId(null);
          }
        } catch (err) {
          console.error('Error polling evaluation status:', err);
        }
      }, 2000);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to retry evaluation');
      console.error('Error retrying evaluation:', err);
    } finally {
      // Don't set retryingId to null here - let polling handle it
    }
  };

  const reanalyzeEvaluation = async (evaluationId) => {
    setReanalyzingId(evaluationId);
    setError(null);
    
    // Clear any existing polling interval for this evaluation
    if (pollingIntervalsRef.current[evaluationId]) {
      clearInterval(pollingIntervalsRef.current[evaluationId]);
      delete pollingIntervalsRef.current[evaluationId];
    }
    
    try {
      const response = await evaluationAPI.reanalyze(evaluationId);
      // Update the evaluation in the list
      setEvaluations(prev => 
        prev.map(evaluation => evaluation.id === evaluationId ? response.data : evaluation)
      );
      // Expand to show processing status
      setExpandedId(evaluationId);
      
      // Start polling for status updates
      const pollInterval = setInterval(async () => {
        try {
          const statusResponse = await evaluationAPI.get(evaluationId);
          const evalData = statusResponse.data;
          
          // Update the evaluation in the list with fresh data
          setEvaluations(prev => 
            prev.map(evaluation => evaluation.id === evaluationId ? evalData : evaluation)
          );
          
          if (evalData.status === 'completed' || evalData.status === 'failed') {
            clearInterval(pollInterval);
            delete pollingIntervalsRef.current[evaluationId];
            setReanalyzingId(null);
            
            // Always fetch full details when completed to ensure all results are loaded
            try {
              const fullResponse = await evaluationAPI.get(evaluationId);
              setEvaluations(prev => 
                prev.map(evaluation => evaluation.id === evaluationId ? fullResponse.data : evaluation)
              );
            } catch (err) {
              console.error('Error fetching updated evaluation details:', err);
            }
          }
        } catch (err) {
          console.error('Error polling evaluation status:', err);
          clearInterval(pollInterval);
          delete pollingIntervalsRef.current[evaluationId];
          setReanalyzingId(null);
        }
      }, 2000);
      
      // Store the interval reference
      pollingIntervalsRef.current[evaluationId] = pollInterval;
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to re-analyze evaluation');
      console.error('Error re-analyzing evaluation:', err);
      setReanalyzingId(null);
    }
  };

  const handleDelete = (evaluationId) => {
    setDeletingId(evaluationId);
    setDeleteModalOpen(true);
  };

  const handleDeleteConfirm = async () => {
    if (!deletingId) return;
    
    const evaluationId = deletingId;
    const evaluationToDelete = evaluations.find(e => e.id === evaluationId);
    
    // Optimistically remove from list
    setEvaluations(prev => prev.filter(e => e.id !== evaluationId));
    setDeleteModalOpen(false);
    setDeletingId(null);
    
    // Close expanded view if this evaluation was expanded
    if (expandedId === evaluationId) {
      setExpandedId(null);
    }
    
    try {
      await evaluationAPI.delete(evaluationId);
      // Success - evaluation already removed from list
    } catch (err) {
      // On error, restore the evaluation to the list
      if (evaluationToDelete) {
        setEvaluations(prev => [...prev, evaluationToDelete].sort((a, b) => 
          new Date(b.created_at) - new Date(a.created_at)
        ));
      }
      setError(err.response?.data?.detail || err.message || 'Failed to delete evaluation');
      console.error('Error deleting evaluation:', err);
    }
  };

  const getScoreColor = (score) => {
    if (!score) return 'text-gray-600 dark:text-gray-400';
    if (score >= 80) return 'text-green-600 dark:text-green-400';
    if (score >= 60) return 'text-yellow-600 dark:text-yellow-400';
    return 'text-red-600 dark:text-red-400';
  };

  const getScoreBgColor = (score) => {
    if (!score) return 'bg-gray-100 dark:bg-gray-700';
    if (score >= 80) return 'bg-green-100 dark:bg-green-900/20';
    if (score >= 60) return 'bg-yellow-100 dark:bg-yellow-900/20';
    return 'bg-red-100 dark:bg-red-900/20';
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'completed':
        return <CheckCircle2 className="h-5 w-5 text-green-500 dark:text-green-400" />;
      case 'failed':
        return <AlertCircle className="h-5 w-5 text-red-500 dark:text-red-400" />;
      case 'processing':
        return <Loader2 className="h-5 w-5 animate-spin text-blue-500" />;
      default:
        return <Clock className="h-5 w-5 text-gray-500 dark:text-gray-400" />;
    }
  };

  return (
    <div className="w-full max-w-7xl mx-auto px-8 py-8">
      <header className="mb-8">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => router.push('/document-evaluator')}
              className="flex items-center gap-2 px-3 py-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-800 rounded transition-colors"
              title="Back to Evaluator"
            >
              <ArrowLeft className="h-5 w-5" />
            </button>
            <FileText className="h-8 w-8 text-blue-600 dark:text-blue-400" />
            <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
              Evaluation History
            </h1>
          </div>
          <button
            onClick={loadEvaluations}
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Loader2 className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
        <p className="mt-2 text-gray-600 dark:text-gray-400">
          View and manage your past document evaluations
        </p>
      </header>

      {error && (
        <div className="mb-6 p-4 bg-red-100 dark:bg-red-900/20 border border-red-300 dark:border-red-800 rounded flex items-center gap-2">
          <AlertCircle className="h-5 w-5 text-red-600 dark:text-red-400" />
          <p className="text-red-700 dark:text-red-400">{error}</p>
        </div>
      )}

      {loading && evaluations.length === 0 ? (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-12 text-center">
          <Loader2 className="h-8 w-8 animate-spin text-blue-500 mx-auto mb-4" />
          <p className="text-gray-600 dark:text-gray-400">Loading evaluations...</p>
        </div>
      ) : evaluations.length === 0 ? (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-12 text-center">
          <FileText className="h-12 w-12 text-gray-400 dark:text-gray-500 mx-auto mb-4" />
          <p className="text-gray-600 dark:text-gray-400 mb-4">No evaluations found</p>
          <button
            onClick={() => router.push('/document-evaluator')}
            className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
          >
            Create New Evaluation
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {evaluations.map((evaluation) => (
            <div
              key={evaluation.id}
              className="bg-white dark:bg-gray-800 rounded-lg shadow overflow-hidden"
            >
              {/* Evaluation Header */}
              <div
                className="p-6 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors"
                onClick={() => toggleExpanded(evaluation.id)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4 flex-1">
                    {getStatusIcon(evaluation.status)}
                    <div className="flex-1">
                      <div className="flex items-center gap-3 mb-2">
                        <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                          Evaluation #{evaluation.id.slice(0, 8)}
                        </h3>
                        <span className="px-2 py-1 text-xs font-medium rounded capitalize bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                          {evaluation.status}
                        </span>
                      </div>
                      <div className="flex items-center gap-4 text-sm text-gray-600 dark:text-gray-400">
                        <span>Created: {formatDate(evaluation.created_at)}</span>
                        {evaluation.completed_at && (
                          <span>Completed: {formatDate(evaluation.completed_at)}</span>
                        )}
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-3 text-sm">
                        {evaluation.service_needs && evaluation.service_needs.length > 0 && (
                          <span className="text-gray-600 dark:text-gray-400">
                            <span className="font-medium">{evaluation.service_needs.length}</span> service needs
                          </span>
                        )}
                        {evaluation.evaluation_criteria && evaluation.evaluation_criteria.length > 0 && (
                          <span className="text-gray-600 dark:text-gray-400">
                            <span className="font-medium">{evaluation.evaluation_criteria.length}</span> criteria
                          </span>
                        )}
                        {evaluation.status === 'completed' && evaluation.criterion_scores && Object.keys(evaluation.criterion_scores).length > 0 && (
                          <div className="flex flex-wrap items-center gap-2">
                            {Object.entries(evaluation.criterion_scores).slice(0, 3).map(([name, score]) => (
                              <span
                                key={name}
                                className={`px-2 py-0.5 rounded text-xs font-medium ${getScoreBgColor(score)} ${getScoreColor(score)}`}
                                title={`${name}: ${score.toFixed(1)}/100`}
                              >
                                {name}: {score.toFixed(0)}
                              </span>
                            ))}
                            {Object.keys(evaluation.criterion_scores).length > 3 && (
                              <span className="text-gray-500 dark:text-gray-400 text-xs">
                                +{Object.keys(evaluation.criterion_scores).length - 3} more
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-4">
                    {evaluation.overall_score !== null && evaluation.overall_score !== undefined && (
                      <div className={`flex items-center gap-2 px-4 py-2 rounded-lg ${getScoreBgColor(evaluation.overall_score)}`}>
                        <TrendingUp className={`h-5 w-5 ${getScoreColor(evaluation.overall_score)}`} />
                        <span className={`text-xl font-bold ${getScoreColor(evaluation.overall_score)}`}>
                          {evaluation.overall_score.toFixed(1)}
                        </span>
                        <span className="text-gray-600 dark:text-gray-400">/ 100</span>
                      </div>
                    )}
                    {/* Show retry button for failed evaluations or completed ones with errors */}
                    {(evaluation.status === 'failed' || 
                      (evaluation.status === 'completed' && (
                        evaluation.error_message?.includes('could not convert string to float') ||
                        evaluation.error_message?.includes('Error during scoring') ||
                        evaluation.results?.some(r => r.explanation?.includes('Error during scoring') || r.explanation?.includes('could not convert string to float'))
                      ))) && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          retryEvaluation(evaluation.id);
                        }}
                        disabled={retryingId === evaluation.id || evaluation.status === 'processing'}
                        className="flex items-center gap-2 px-3 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
                        title="Retry evaluation"
                      >
                        {retryingId === evaluation.id ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Retrying...
                          </>
                        ) : (
                          <>
                            <RefreshCw className="h-4 w-4" />
                            Retry
                          </>
                        )}
                      </button>
                    )}
                    {/* Show re-analyze button for completed evaluations */}
                    {evaluation.status === 'completed' && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          reanalyzeEvaluation(evaluation.id);
                        }}
                        disabled={reanalyzingId === evaluation.id || evaluation.status === 'processing'}
                        className="flex items-center gap-2 px-3 py-2 bg-green-500 text-white rounded hover:bg-green-600 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
                        title="Re-analyze evaluation (uses existing chunks, faster than retry)"
                      >
                        {reanalyzingId === evaluation.id ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Re-analyzing...
                          </>
                        ) : (
                          <>
                            <TrendingUp className="h-4 w-4" />
                            Re-analyze
                          </>
                        )}
                      </button>
                    )}
                    {/* Show delete button for completed evaluations */}
                    {evaluation.status === 'completed' && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDelete(evaluation.id);
                        }}
                        disabled={deletingId === evaluation.id}
                        className="flex items-center gap-2 px-3 py-2 bg-red-500 text-white rounded hover:bg-red-600 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
                        title="Delete evaluation"
                      >
                        <Trash2 className="h-4 w-4" />
                        Delete
                      </button>
                    )}
                    {expandedId === evaluation.id ? (
                      <ChevronUp className="h-5 w-5 text-gray-500 dark:text-gray-400" />
                    ) : (
                      <ChevronDown className="h-5 w-5 text-gray-500 dark:text-gray-400" />
                    )}
                  </div>
                </div>
              </div>

              {/* Expanded Details */}
              {expandedId === evaluation.id && (
                <div className="border-t border-gray-200 dark:border-gray-700 p-6">
                  {loadingDetails[evaluation.id] ? (
                    <div className="flex items-center justify-center py-8">
                      <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
                      <span className="ml-2 text-gray-600 dark:text-gray-400">Loading details...</span>
                    </div>
                  ) : evaluation.status === 'completed' ? (
                    <EvaluationResults evaluation={evaluation} />
                  ) : evaluation.status === 'failed' ? (
                    <div className="p-4 bg-red-50 dark:bg-red-900/20 rounded-lg">
                      <div className="flex items-center gap-2 text-red-600 dark:text-red-400 mb-2">
                        <AlertCircle className="h-5 w-5" />
                        <h4 className="font-semibold">Evaluation Failed</h4>
                      </div>
                      <p className="text-red-700 dark:text-red-400">
                        {evaluation.error_message || 'An error occurred during evaluation'}
                      </p>
                    </div>
                  ) : (
                    <div className="p-4 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
                      <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400">
                        <Loader2 className="h-5 w-5 animate-spin" />
                        <span>Evaluation is still processing...</span>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      <ConfirmationModal
        isOpen={deleteModalOpen}
        onClose={() => {
          setDeleteModalOpen(false);
          setDeletingId(null);
        }}
        onConfirm={handleDeleteConfirm}
        title="Delete Evaluation"
        message="Are you sure you want to delete this evaluation? This action cannot be undone and will delete all evaluation results and related data."
        confirmText="Delete"
        cancelText="Cancel"
        variant="danger"
        confirmButtonClass="bg-red-600 hover:bg-red-700"
      />
    </div>
  );
}

