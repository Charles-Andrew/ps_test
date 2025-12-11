'use client'

import { useState, useEffect } from 'react';
import { useDocumentEvaluator } from '@/hooks/useDocumentEvaluator';
import PDFUpload from '@/components/PDFUpload';
import EvaluationResults from '@/components/EvaluationResults';
import { FileText, ArrowLeft, Loader2, CheckCircle2, AlertCircle, RefreshCw, Trash2, History } from 'lucide-react';
import { useRouter } from 'next/navigation';

export default function DocumentEvaluator() {
  const router = useRouter();
  const {
    docA,
    docB,
    evaluation,
    loading,
    processing,
    error,
    isRestoring,
    uploadDocumentA,
    uploadDocumentB,
    createEvaluation,
    deleteDocumentA,
    deleteDocumentB,
    refreshEvaluation,
    reset,
  } = useDocumentEvaluator();

  const [step, setStep] = useState(1); // 1: Upload Doc A, 2: Upload Doc B, 3: Evaluate, 4: Results

  // Update step based on restored state when restoration is complete
  useEffect(() => {
    if (!isRestoring) {
      // If evaluation exists and is completed, show results
      if (evaluation && evaluation.status === 'completed') {
        setStep(4);
      } 
      // If evaluation exists and is processing, show results with processing indicator
      else if (evaluation && evaluation.status === 'processing') {
        setStep(4);
      }
      // If evaluation exists and failed, show results with error
      else if (evaluation && evaluation.status === 'failed') {
        setStep(4);
      }
      // If both documents are uploaded, show evaluate button
      else if (docA && docB) {
        setStep(3);
      } 
      // If only document A is uploaded, show upload document B
      else if (docA) {
        setStep(2);
      } 
      // Otherwise (no documents or evaluation is pending), show upload document A
      else {
        setStep(1);
      }
    } else {
      // While restoring, ensure step is set to 1 as default
      setStep(1);
    }
  }, [docA, docB, evaluation, isRestoring]);

  const handleDocAUpload = async (documentData) => {
    try {
      // PDFUpload already uploaded the file and linked it to evaluation via evaluationId prop
      // Refresh evaluation to get updated doc_a_id and load the document
      await refreshEvaluation();
      setStep(2);
    } catch (err) {
      console.error('Failed to refresh Document A:', err);
    }
  };

  const handleDocBUpload = async (documentData) => {
    try {
      // PDFUpload already uploaded the file and linked it to evaluation via evaluationId prop
      // Refresh evaluation to get updated doc_b_id and load the document
      await refreshEvaluation();
      setStep(3);
    } catch (err) {
      console.error('Failed to refresh Document B:', err);
    }
  };

  const handleEvaluate = async () => {
    try {
      await createEvaluation();
      setStep(4);
    } catch (err) {
      console.error('Failed to create evaluation:', err);
    }
  };

  const handleReset = () => {
    reset();
    setStep(1);
  };

  const handleBack = () => {
    if (step > 1) {
      setStep(step - 1);
    }
  };

  const handleDeleteDocumentA = async () => {
    try {
      await deleteDocumentA();
      // If document B exists, also clear it when deleting document A
      if (docB) {
        setDocumentB(null);
      }
      setStep(1);
    } catch (err) {
      console.error('Failed to delete Document A:', err);
    }
  };

  const handleDeleteDocumentB = async () => {
    try {
      await deleteDocumentB();
      setStep(2);
    } catch (err) {
      console.error('Failed to delete Document B:', err);
    }
  };

  return (
    <div className="w-full max-w-7xl mx-auto px-8 py-8">
      <header className="mb-8">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            {step > 1 && (
              <button
                onClick={handleBack}
                className="flex items-center gap-2 px-3 py-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-800 rounded transition-colors"
                title="Go back"
              >
                <ArrowLeft className="h-5 w-5" />
              </button>
            )}
            <FileText className="h-8 w-8 text-blue-600 dark:text-blue-400" />
            <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
              Document Evaluator
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => router.push('/document-evaluator/history')}
              className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600"
            >
              <History className="h-4 w-4" />
              View History
            </button>
            {(docA || docB || evaluation) && (
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600"
              >
                <RefreshCw className="h-4 w-4" />
                Reset
              </button>
            )}
          </div>
        </div>
        <p className="mt-2 text-gray-600 dark:text-gray-400">
          Compare Document A (requirements/criteria) against Document B (service offerings)
        </p>
      </header>

      {error && (
        <div className="mb-6 p-4 bg-red-100 dark:bg-red-900/20 border border-red-300 dark:border-red-800 rounded flex items-center gap-2">
          <AlertCircle className="h-5 w-5 text-red-600 dark:text-red-400" />
          <p className="text-red-700 dark:text-red-400">{error}</p>
        </div>
      )}

      {/* Loading indicator while restoring session */}
      {isRestoring && (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="flex items-center justify-center gap-3 py-8">
            <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
            <p className="text-lg text-gray-700 dark:text-gray-300">
              Loading...
            </p>
          </div>
        </div>
      )}


      {/* Step 1: Upload Document A */}
      {!isRestoring && step === 1 && (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
            Step 1: Upload Document A (Requirements/Criteria)
          </h2>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
            Upload the document containing requirements and evaluation criteria
          </p>
          <PDFUpload
            onUploadSuccess={handleDocAUpload}
            onUploadError={(err) => console.error('Upload error:', err)}
            useEvaluationAPI={true}
            documentType="a"
            evaluationId={evaluation?.id}
          />
        </div>
      )}

      {/* Step 2: Upload Document B */}
      {!isRestoring && step === 2 && docA && (
        <div className="space-y-6">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-5 w-5 text-green-500 dark:text-green-400" />
                <h2 className="text-xl font-semibold text-gray-800 dark:text-gray-200">
                  Document A Uploaded
                </h2>
              </div>
              <button
                onClick={handleDeleteDocumentA}
                disabled={loading}
                className="flex items-center gap-2 px-3 py-2 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                title="Delete Document A"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Trash2 className="h-4 w-4" />
                )}
                <span className="text-sm">Delete</span>
              </button>
            </div>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
              <strong>File:</strong> {docA.original_filename}
            </p>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              <strong>Pages:</strong> {docA.total_pages}
            </p>
          </div>

          <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
              Step 2: Upload Document B (Service Offerings)
            </h2>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
              Upload the document containing service offerings to be evaluated
            </p>
            <PDFUpload
              onUploadSuccess={handleDocBUpload}
              onUploadError={(err) => console.error('Upload error:', err)}
              useEvaluationAPI={true}
              documentType="b"
              evaluationId={evaluation?.id}
            />
          </div>
        </div>
      )}

      {/* Step 3: Evaluate */}
      {!isRestoring && step === 3 && docA && docB && (
        <div className="space-y-6">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <div className="flex items-center gap-2 mb-4">
              <CheckCircle2 className="h-5 w-5 text-green-500 dark:text-green-400" />
              <h2 className="text-xl font-semibold text-gray-800 dark:text-gray-200">
                Both Documents Uploaded
              </h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
              <div className="p-4 bg-gray-50 dark:bg-gray-700/50 rounded">
                <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Document A
                </p>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  {docA.original_filename}
                </p>
              </div>
              <div className="p-4 bg-gray-50 dark:bg-gray-700/50 rounded relative">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Document B
                  </p>
                  <button
                    onClick={handleDeleteDocumentB}
                    disabled={loading}
                    className="flex items-center gap-1 px-2 py-1 text-red-600 dark:text-red-400 hover:bg-red-100 dark:hover:bg-red-900/30 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Delete Document B"
                  >
                    {loading ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <Trash2 className="h-3 w-3" />
                    )}
                  </button>
                </div>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  {docB.original_filename}
                </p>
              </div>
            </div>

            <button
              onClick={handleEvaluate}
              disabled={loading || processing}
              className="w-full px-4 py-3 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 font-semibold"
            >
              {processing ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  Processing Evaluation...
                </>
              ) : (
                <>
                  <FileText className="h-5 w-5" />
                  Start Evaluation
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Step 4: Results */}
      {!isRestoring && step === 4 && evaluation && (
        <div className="space-y-6">
          {processing && (
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <div className="flex items-center justify-center gap-3 py-8">
                <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
                <p className="text-lg text-gray-700 dark:text-gray-300">
                  Processing evaluation...
                </p>
              </div>
            </div>
          )}

          {evaluation.status === 'completed' && (
            <EvaluationResults evaluation={evaluation} />
          )}

          {evaluation.status === 'failed' && (
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <div className="flex items-center gap-2 text-red-600 dark:text-red-400 mb-4">
                <AlertCircle className="h-5 w-5" />
                <h2 className="text-xl font-semibold">Evaluation Failed</h2>
              </div>
              <p className="text-gray-700 dark:text-gray-300">
                {evaluation.error_message || 'An error occurred during evaluation'}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

