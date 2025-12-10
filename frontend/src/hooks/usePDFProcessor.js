// src/hooks/usePDFProcessor.js

import { useState } from 'react';
import { documentAPI, jobAPI } from '../services/api';

export function usePDFProcessor() {
  const [document, setDocument] = useState(null);
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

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
  };

  return {
    document,
    job,
    loading,
    error,
    uploadDocument,
    createJob,
    setDocumentData,
    reset,
  };
}

