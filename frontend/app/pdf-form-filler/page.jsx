'use client'

import { useState, useEffect, useCallback } from 'react';
import { usePDFProcessor } from '@/hooks/usePDFProcessor';
import PDFUpload from '@/components/PDFUpload';
import dynamic from 'next/dynamic';
import PageSelector from '@/components/PageSelector';
import { documentAPI, jobAPI } from '@/services/api';
import { FileText, RefreshCw, File, ArrowLeft, Loader2, CheckCircle2, Trash2, Download } from 'lucide-react';
import ConfirmationModal from '@/components/ConfirmationModal';

// Dynamically import PDFPreview with SSR disabled
const PDFPreview = dynamic(() => import('@/components/PDFPreview'), { ssr: false });

export default function AiDocFiller() {
  const { document, job, loading, processing, error, uploadDocument, createJob, setDocumentData, reset } = usePDFProcessor();
  const [selectedPage, setSelectedPage] = useState('1');
  const [context, setContext] = useState('');
  const [uploadedDocuments, setUploadedDocuments] = useState([]);
  const [loadingDocuments, setLoadingDocuments] = useState(false);
  const [completedJobs, setCompletedJobs] = useState([]);
  const [loadingJobs, setLoadingJobs] = useState(false);
  const [selectedJobId, setSelectedJobId] = useState(null);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [jobToDelete, setJobToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteDocumentModalOpen, setDeleteDocumentModalOpen] = useState(false);
  const [documentToDelete, setDocumentToDelete] = useState(null);
  const [deletingDocument, setDeletingDocument] = useState(false);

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

  const parsePageNumbers = (pageInput) => {
    // Parse comma-separated pages (1-indexed) and return all valid page numbers
    // Convert to 0-indexed for backend
    const pages = pageInput
      .split(',')
      .map(p => p.trim())
      .filter(p => p !== '')
      .map(p => parseInt(p))
      .filter(p => !isNaN(p) && p >= 1);
    
    // Convert 1-indexed to 0-indexed for backend and remove duplicates
    const uniquePages = [...new Set(pages.map(p => p - 1))];
    return uniquePages;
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

  const waitForJobCompletion = async (jobId) => {
    const { jobAPI } = await import('@/services/api');
    const maxWaitTime = 300000; // 5 minutes max
    const pollInterval = 2000; // 2 seconds
    const startTime = Date.now();
    
    while (Date.now() - startTime < maxWaitTime) {
      try {
        const response = await jobAPI.get(jobId);
        const jobData = response.data;
        
        if (jobData.status === 'completed') {
          return jobData;
        } else if (jobData.status === 'failed') {
          throw new Error(jobData.error_message || 'Job failed');
        }
        
        // Job is still processing, wait and poll again
        await new Promise(resolve => setTimeout(resolve, pollInterval));
      } catch (err) {
        console.error('Error polling job status:', err);
        throw err;
      }
    }
    
    throw new Error('Job processing timeout');
  };

  const handleProcess = async () => {
    if (!document) return;
    try {
      // Parse all comma-separated page numbers (1-indexed) and convert to 0-indexed for backend
      const pageNumbers = parsePageNumbers(selectedPage);
      
      if (pageNumbers.length === 0) {
        console.error('No valid page numbers provided');
        return;
      }
      
      // Validate all page numbers are within document range
      const invalidPages = pageNumbers.filter(p => p < 0 || p >= document.total_pages);
      if (invalidPages.length > 0) {
        console.error(`Invalid page numbers: ${invalidPages.map(p => p + 1).join(', ')}`);
        return;
      }
      
      // Create and process jobs sequentially to avoid race conditions
      // Each job will use the output from the previous job as input
      for (let i = 0; i < pageNumbers.length; i++) {
        const pageNumber = pageNumbers[i];
        console.log(`Processing page ${pageNumber + 1} (${i + 1}/${pageNumbers.length})...`);
        
        // Create job
        const job = await createJob(document.id, pageNumber, context);
        
        // Wait for this job to complete before starting the next one
        if (i < pageNumbers.length - 1) {
          await waitForJobCompletion(job.id);
          console.log(`Page ${pageNumber + 1} completed, proceeding to next page...`);
        }
      }
    } catch (err) {
      console.error('Failed to process pages:', err);
    }
  };

  const handleReset = () => {
    reset();
    setSelectedPage('1');
    setContext('');
    setSelectedJobId(null);
    setCompletedJobs([]);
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
    setSelectedJobId(null); // Reset selected job when document changes
  };

  const fetchCompletedJobs = useCallback(async (documentId) => {
    if (!documentId) {
      setCompletedJobs([]);
      return;
    }
    
    setLoadingJobs(true);
    try {
      const response = await jobAPI.getByDocument(documentId, 'completed');
      const jobs = response.data || [];
      setCompletedJobs(jobs);
    } catch (err) {
      console.error('Failed to fetch completed jobs:', err);
      setCompletedJobs([]);
    } finally {
      setLoadingJobs(false);
    }
  }, []);

  useEffect(() => {
    if (!document) {
      fetchDocuments();
      setCompletedJobs([]);
      setSelectedJobId(null);
    } else {
      fetchCompletedJobs(document.id);
    }
  }, [document, fetchDocuments, fetchCompletedJobs]);

  // Refresh completed jobs after processing completes
  useEffect(() => {
    if (job?.status === 'completed' && document) {
      fetchCompletedJobs(document.id);
    }
  }, [job?.status, job?.completed_at, document, fetchCompletedJobs]);

  const handleJobClick = (job) => {
    setSelectedJobId(job.id);
  };

  const handleDeleteClick = (e, job) => {
    e.stopPropagation(); // Prevent card click
    setJobToDelete(job);
    setDeleteModalOpen(true);
  };

  const handleDeleteConfirm = async () => {
    if (!jobToDelete) return;

    setDeleting(true);
    try {
      await jobAPI.delete(jobToDelete.id);
      
      // If deleted job was selected, reset to original document
      if (selectedJobId === jobToDelete.id) {
        setSelectedJobId(null);
      }
      
      // Refresh completed jobs list
      if (document) {
        await fetchCompletedJobs(document.id);
      }
      
      setDeleteModalOpen(false);
      setJobToDelete(null);
    } catch (err) {
      console.error('Failed to delete job:', err);
      // You could add error toast/notification here
    } finally {
      setDeleting(false);
    }
  };

  const handleDeleteCancel = () => {
    setDeleteModalOpen(false);
    setJobToDelete(null);
  };

  const handleDeleteDocumentClick = (e, doc) => {
    e.stopPropagation(); // Prevent document selection
    setDocumentToDelete(doc);
    setDeleteDocumentModalOpen(true);
  };

  const handleDeleteDocumentConfirm = async () => {
    if (!documentToDelete) return;

    setDeletingDocument(true);
    try {
      await documentAPI.delete(documentToDelete.id);
      
      // If deleted document was the currently selected one, reset
      if (document && document.id === documentToDelete.id) {
        handleReset();
      }
      
      // Refresh documents list
      await fetchDocuments();
      
      setDeleteDocumentModalOpen(false);
      setDocumentToDelete(null);
    } catch (err) {
      console.error('Failed to delete document:', err);
      // You could add error toast/notification here
    } finally {
      setDeletingDocument(false);
    }
  };

  const handleDeleteDocumentCancel = () => {
    setDeleteDocumentModalOpen(false);
    setDocumentToDelete(null);
  };

  const handleShowOriginal = () => {
    setSelectedJobId(null);
  };

  const handleDownload = async (e, job) => {
    e.stopPropagation(); // Prevent card click
    
    try {
      const response = await jobAPI.download(job.id);
      
      // Create blob from response
      const blob = new Blob([response.data], { type: 'application/pdf' });
      
      // Create download link
      const url = window.URL.createObjectURL(blob);
      const link = window.document.createElement('a');
      link.href = url;
      
      // Get filename from response headers or use default
      const contentDisposition = response.headers['content-disposition'];
      let filename = `filled_${job.id}.pdf`;
      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename="?(.+)"?/i);
        if (filenameMatch) {
          filename = filenameMatch[1];
        }
      }
      
      link.setAttribute('download', filename);
      window.document.body.appendChild(link);
      link.click();
      
      // Cleanup
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Failed to download job:', err);
      // You could add error toast/notification here
    }
  };

  // Format job ID for display (show first 8 and last 4 characters)
  const formatJobId = (id) => {
    if (!id || id.length <= 12) return id;
    return `${id.substring(0, 8)}...${id.substring(id.length - 4)}`;
  };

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
                      <div
                        key={doc.id}
                        className="w-full flex items-center gap-3 p-3 border border-gray-300 dark:border-gray-600 rounded hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
                      >
                        <button
                          onClick={() => handleSelectDocument(doc)}
                          className="flex-1 flex items-center gap-3 text-left min-w-0"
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
                        <button
                          onClick={(e) => handleDeleteDocumentClick(e, doc)}
                          className="flex items-center justify-center gap-2 px-2 py-1.5 text-xs text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-900/20 rounded transition-colors flex-shrink-0"
                          title="Delete document"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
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
          <div className="flex gap-6">
            <div className="flex-1 space-y-6">
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-xl font-semibold text-gray-800 dark:text-gray-200">
                    Document: {document.original_filename}
                  </h2>
                  {selectedJobId && (
                    <button
                      onClick={handleShowOriginal}
                      className="px-3 py-1.5 text-sm font-medium text-blue-600 dark:text-blue-400 hover:text-blue-700 dark:hover:text-blue-300 border border-blue-300 dark:border-blue-600 rounded hover:bg-blue-50 dark:hover:bg-blue-900/20 transition-colors"
                    >
                      Show Original
                    </button>
                  )}
                </div>
                {processing ? (
                  <div className="border rounded-lg p-8 bg-white dark:bg-gray-800 flex flex-col items-center justify-center min-h-[600px]">
                    <Loader2 className="h-12 w-12 animate-spin text-blue-500 mb-4" />
                    <p className="text-gray-600 dark:text-gray-400">Processing PDF form...</p>
                  </div>
                ) : (
                  <PDFPreview
                    key={`${selectedJobId || document.id}-${job?.completed_at || job?.updated_at || ''}`}
                    fileUrl={(() => {
                      // If a job is selected, use its output file URL
                      if (selectedJobId) {
                        const selectedJob = completedJobs.find(j => j.id === selectedJobId);
                        if (selectedJob?.output_file_url) {
                          const baseUrl = `http://localhost:8000${selectedJob.output_file_url}`;
                          const cacheBuster = selectedJob.completed_at 
                            ? `?t=${new Date(selectedJob.completed_at).getTime()}` 
                            : '';
                          return `${baseUrl}${cacheBuster}`;
                        }
                      }
                      
                      // Otherwise, use document file URL
                      const baseUrl = document.file_url ? `http://localhost:8000${document.file_url}` : `http://localhost:8000${document.file_path}`;
                      // Add cache-busting parameter to force refresh after processing completes
                      // Use completed_at timestamp to ensure we get the updated PDF
                      const cacheBuster = job?.status === 'completed' && job?.completed_at 
                        ? `?t=${new Date(job.completed_at).getTime()}` 
                        : job?.updated_at
                        ? `?t=${new Date(job.updated_at).getTime()}`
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

              {!selectedJobId && (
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
              )}
            </div>

            {/* Completed Jobs Sidebar */}
            {completedJobs.length > 0 && (
              <div className="w-80 flex-shrink-0">
                <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 sticky top-8">
                  <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                    Completed Jobs
                  </h2>
                  {loadingJobs ? (
                    <div className="flex items-center justify-center py-8">
                      <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
                    </div>
                  ) : completedJobs.length === 0 ? (
                    <p className="text-sm text-gray-500 dark:text-gray-400 text-center py-4">
                      No completed jobs yet
                    </p>
                  ) : (
                    <div className="space-y-2 max-h-[calc(100vh-200px)] overflow-y-auto">
                      {completedJobs.map((job) => (
                        <div
                          key={job.id}
                          className={`w-full p-3 border rounded transition-colors ${
                            selectedJobId === job.id
                              ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20 dark:border-blue-400'
                              : 'border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700'
                          }`}
                        >
                          <button
                            onClick={() => handleJobClick(job)}
                            className="w-full text-left flex items-start gap-2"
                          >
                            <CheckCircle2 className={`h-5 w-5 flex-shrink-0 mt-0.5 ${
                              selectedJobId === job.id
                                ? 'text-blue-500 dark:text-blue-400'
                                : 'text-green-500 dark:text-green-400'
                            }`} />
                            <div className="flex-1 min-w-0">
                              <p className="font-medium text-sm text-gray-900 dark:text-white">
                                {formatJobId(job.id)}
                              </p>
                              {job.completed_at && (
                                <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                  {new Date(job.completed_at).toLocaleString()}
                                </p>
                              )}
                            </div>
                          </button>
                          <div className="mt-2 flex gap-2">
                            <button
                              onClick={(e) => handleDownload(e, job)}
                              className="flex-1 flex items-center justify-center gap-2 px-2 py-1.5 text-xs text-blue-600 dark:text-blue-400 hover:text-blue-700 dark:hover:text-blue-300 hover:bg-blue-50 dark:hover:bg-blue-900/20 rounded transition-colors"
                              title="Download filled PDF"
                            >
                              <Download className="h-4 w-4" />
                              Download
                            </button>
                            <button
                              onClick={(e) => handleDeleteClick(e, job)}
                              className="flex-1 flex items-center justify-center gap-2 px-2 py-1.5 text-xs text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-900/20 rounded transition-colors"
                              title="Delete job"
                            >
                              <Trash2 className="h-4 w-4" />
                              Delete
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Delete Job Confirmation Modal */}
        <ConfirmationModal
          isOpen={deleteModalOpen}
          title="Delete Job"
          message={`Are you sure you want to delete this job? This action cannot be undone and will also delete the associated output file.`}
          confirmText={deleting ? 'Deleting...' : 'Delete'}
          cancelText="Cancel"
          onConfirm={handleDeleteConfirm}
          onCancel={handleDeleteCancel}
          variant="danger"
        />

        {/* Delete Document Confirmation Modal */}
        <ConfirmationModal
          isOpen={deleteDocumentModalOpen}
          title="Delete Document"
          message="Are you sure you want to delete this document? This will also delete all associated processing jobs and output files. This action cannot be undone."
          confirmText={deletingDocument ? 'Deleting...' : 'Delete'}
          cancelText="Cancel"
          onConfirm={handleDeleteDocumentConfirm}
          onCancel={handleDeleteDocumentCancel}
          variant="danger"
        />
    </div>
  );
}

