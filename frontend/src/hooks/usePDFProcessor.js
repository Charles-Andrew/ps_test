// src/hooks/usePDFProcessor.js

import { useState, useEffect, useRef } from 'react';
import { documentAPI, jobAPI } from '../services/api';

export function usePDFProcessor() {
  const [document, setDocument] = useState(null);
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState(null);
  const pollingIntervalRef = useRef(null);

  const uploadDocument = async (file) => {
    setLoading(true);
    setError(null);
    try {
      const response = await documentAPI.upload(file);
      setDocument(response.data);
      return response.data;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Upload failed';
      setError(errorMsg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const createJob = async (documentId, pageNumber, context = '') => {
    setLoading(true);
    setError(null);
    setProcessing(true);
    try {
      const response = await jobAPI.create({
        document_id: documentId,
        page_number: pageNumber,
        context: context,
      });
      setJob(response.data);
      return response.data;
    } catch (err) {
      const errorMsg = err.response?.data?.error || err.message || 'Job creation failed';
      setError(errorMsg);
      setProcessing(false);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const setDocumentData = (doc) => {
    setDocument(doc);
    setError(null);
  };

  const reset = () => {
    setDocument(null);
    setJob(null);
    setError(null);
    setProcessing(false);
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
  };

  // Poll for job status when processing
  useEffect(() => {
    if (!job?.id || !processing) {
      return;
    }

    // Clear any existing interval
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
    }

    const pollJobStatus = async () => {
      try {
        const response = await jobAPI.get(job.id);
        const jobData = response.data;
        setJob(jobData);

        // If job is completed or failed, stop polling and refresh document
        if (jobData.status === 'completed' || jobData.status === 'failed') {
          setProcessing(false);
          if (pollingIntervalRef.current) {
            clearInterval(pollingIntervalRef.current);
            pollingIntervalRef.current = null;
          }

          // If completed, refresh the document to get updated file
          if (jobData.status === 'completed' && document?.id) {
            try {
              const docResponse = await documentAPI.get(document.id);
              setDocument(docResponse.data);
            } catch (err) {
              console.error('Failed to refresh document:', err);
            }
          }
        }
      } catch (err) {
        console.error('Failed to poll job status:', err);
        setProcessing(false);
        if (pollingIntervalRef.current) {
          clearInterval(pollingIntervalRef.current);
          pollingIntervalRef.current = null;
        }
      }
    };

    // Initial poll
    pollJobStatus();

    // Poll every 2 seconds
    pollingIntervalRef.current = setInterval(pollJobStatus, 2000);

    // Cleanup on unmount or when dependencies change
    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
    };
  }, [job?.id, processing, document?.id]);

  return {
    document,
    job,
    loading,
    processing,
    error,
    uploadDocument,
    createJob,
    setDocumentData,
    reset,
  };
}

