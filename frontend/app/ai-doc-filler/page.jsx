'use client'

import { useState, useEffect, useCallback } from 'react';
import { usePDFProcessor } from '@/hooks/usePDFProcessor';
import PDFUpload from '@/components/PDFUpload';
import dynamic from 'next/dynamic';
import PageSelector from '@/components/PageSelector';
import { documentAPI } from '@/services/api';
import { FileText, RefreshCw, File, ArrowLeft, Loader2 } from 'lucide-react';

// Dynamically import PDFPreview with SSR disabled
const PDFPreview = dynamic(() => import('@/components/PDFPreview'), { ssr: false });

export default function AiDocFiller() {
  const { document, job, loading, processing, error, uploadDocument, createJob, setDocumentData, reset } = usePDFProcessor();
  const [selectedPage, setSelectedPage] = useState('1');
  const [context, setContext] = useState('');
  const [uploadedDocuments, setUploadedDocuments] = useState([]);
  const [loadingDocuments, setLoadingDocuments] = useState(false);

  const handleUploadSuccess = (doc) => {
    console.log('Document uploaded:', doc);
    setDocumentData(doc);
  };

  const handleUploadError = (err) => {
    console.error('Upload error:', err);
  };

  const handlePageSelect = (page) => {
    setSelectedPage(page);
  };

  const parsePageNumber = (pageInput) => {
    // Parse comma-separated pages (1-indexed) and return the first valid page number
    // Convert to 0-indexed for backend
    const pages = pageInput
      .split(',')
      .map(p => p.trim())
      .filter(p => p !== '')
      .map(p => parseInt(p))
      .filter(p => !isNaN(p) && p >= 1);
    
    // Convert 1-indexed to 0-indexed for backend
    return pages.length > 0 ? pages[0] - 1 : 0;
  };

  const parsePageNumberForPreview = (pageInput) => {
    // Parse comma-separated pages (1-indexed) and return the first valid page number
    // Convert to 0-indexed for PDFPreview (which expects 0-indexed)
    const pages = pageInput
      .split(',')
      .map(p => p.trim())
      .filter(p => p !== '')
      .map(p => parseInt(p))
      .filter(p => !isNaN(p) && p >= 1);
    
    // Convert 1-indexed to 0-indexed for PDFPreview
    return pages.length > 0 ? pages[0] - 1 : 0;
  };

  const handleProcess = async () => {
    if (!document) return;
    try {
      // Parse the page input (1-indexed) and convert to 0-indexed for backend
      const pageNumber = parsePageNumber(selectedPage);
      await createJob(document.id, pageNumber, context);
    } catch (err) {
      console.error('Failed to create job:', err);
    }
  };

  const handleReset = () => {
    reset();
    setSelectedPage('1');
    setContext('');
  };

  const fetchDocuments = useCallback(async () => {
    setLoadingDocuments(true);
    try {
      const response = await documentAPI.list();
      // Handle paginated response (DRF returns {results: [...], count: ...})
      // or direct array response
      const documents = response.data?.results || response.data || [];
      setUploadedDocuments(documents);
    } catch (err) {
      console.error('Failed to fetch documents:', err);
      setUploadedDocuments([]);
    } finally {
      setLoadingDocuments(false);
    }
  }, []);

  const handleSelectDocument = (doc) => {
    setDocumentData(doc);
  };

  useEffect(() => {
    if (!document) {
      fetchDocuments();
    }
  }, [document, fetchDocuments]);

  const handleBack = () => {
    handleReset();
  };

  return (
    <div className="w-full max-w-7xl mx-auto px-8 py-8">
        <header className="mb-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              {document && (
                <button
                  onClick={handleBack}
                  className="flex items-center gap-2 px-3 py-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-800 rounded transition-colors"
                  title="Go back to upload page"
                >
                  <ArrowLeft className="h-5 w-5" />
                </button>
              )}
              <FileText className="h-8 w-8 text-blue-600 dark:text-blue-400" />
              <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                PDF Form Filler
              </h1>
            </div>
            {(document || job) && (
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600"
              >
                <RefreshCw className="h-4 w-4" />
                Reset
              </button>
            )}
          </div>
          <p className="mt-2 text-gray-600 dark:text-gray-400">
            Upload a PDF form and let AI fill it automatically
          </p>
        </header>

        {error && (
          <div className="mb-6 p-4 bg-red-100 dark:bg-red-900/20 border border-red-300 dark:border-red-800 rounded">
            <p className="text-red-700 dark:text-red-400">{error}</p>
          </div>
        )}

        {!document ? (
          <div className="space-y-6">
            {uploadedDocuments.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                  Previously Uploaded Documents
                </h2>
                {loadingDocuments ? (
                  <p className="text-gray-600 dark:text-gray-400">Loading documents...</p>
                ) : (
                  <div className="space-y-2">
                    {uploadedDocuments.map((doc) => (
                      <button
                        key={doc.id}
                        onClick={() => handleSelectDocument(doc)}
                        className="w-full flex items-center gap-3 p-3 text-left border border-gray-300 dark:border-gray-600 rounded hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
                      >
                        <File className="h-5 w-5 text-blue-600 dark:text-blue-400 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-gray-900 dark:text-white truncate">
                            {doc.original_filename}
                          </p>
                          <p className="text-sm text-gray-500 dark:text-gray-400">
                            {doc.total_pages} page{doc.total_pages !== 1 ? 's' : ''} • 
                            {' '}{new Date(doc.uploaded_at).toLocaleDateString()}
                          </p>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                {uploadedDocuments.length > 0 ? 'Or Upload New PDF' : 'Step 1: Upload PDF'}
              </h2>
              <PDFUpload
                onUploadSuccess={(doc) => {
                  handleUploadSuccess(doc);
                  fetchDocuments(); // Refresh the list after upload
                }}
                onUploadError={handleUploadError}
              />
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                Document: {document.original_filename}
              </h2>
              {processing ? (
                <div className="border rounded-lg p-8 bg-white dark:bg-gray-800 flex flex-col items-center justify-center min-h-[600px]">
                  <Loader2 className="h-12 w-12 animate-spin text-blue-500 mb-4" />
                  <p className="text-gray-600 dark:text-gray-400">Processing PDF form...</p>
                </div>
              ) : (
                <PDFPreview
                  key={job?.completed_at || document.id}
                  fileUrl={(() => {
                    const baseUrl = document.file_url ? `http://localhost:8000${document.file_url}` : `http://localhost:8000${document.file_path}`;
                    // Add cache-busting parameter to force refresh after processing
                    const cacheBuster = job?.status === 'completed' && job?.completed_at 
                      ? `?t=${new Date(job.completed_at).getTime()}` 
                      : '';
                    return `${baseUrl}${cacheBuster}`;
                  })()}
                  onPageSelect={(page) => {
                    // PDFPreview passes 0-indexed page, convert to 1-indexed for user
                    handlePageSelect((page + 1).toString());
                  }}
                  selectedPage={parsePageNumberForPreview(selectedPage)}
                />
              )}
            </div>

            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                Step 2: Select Page & Context
              </h2>
              <PageSelector
                totalPages={document.total_pages}
                selectedPage={selectedPage}
                onPageSelect={handlePageSelect}
              />
              <div className="mt-4">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                  Context (optional):
                </label>
                <textarea
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  placeholder="Provide any context about what to fill in the form..."
                  className="w-full px-3 py-2 border rounded dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                  rows={3}
                  disabled={processing}
                />
              </div>
              <button
                onClick={handleProcess}
                disabled={loading || processing}
                className="mt-4 w-full px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {processing ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Processing...
                  </>
                ) : (
                  'Process Form'
                )}
              </button>
            </div>
          </div>
        )}
    </div>
  );
}

