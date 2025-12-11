'use client'

import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, AlertCircle } from 'lucide-react';
import { documentAPI, evaluationDocumentAPI } from '@/services/api';

export default function PDFUpload({ onUploadSuccess, onUploadError, useEvaluationAPI = false, documentType = null, evaluationId = null }) {
  const [uploadError, setUploadError] = useState(null);

  const onDrop = useCallback(async (acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;

    // Explicit validation: check file type and extension
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
      const errorMsg = 'Invalid file type. Only PDF files are accepted.';
      setUploadError(errorMsg);
      onUploadError?.(new Error(errorMsg));
      return;
    }

    setUploadError(null);
    try {
      let response;
      if (useEvaluationAPI) {
        // Use evaluationDocumentAPI for document evaluator
        response = await evaluationDocumentAPI.upload(file, documentType, evaluationId);
      } else {
        // Use documentAPI for regular PDF filler
        response = await documentAPI.upload(file, documentType);
      }
      // Pass the response data to the callback
      // Note: For document evaluator, the parent should use this data directly, not upload again
      onUploadSuccess?.(response.data);
    } catch (error) {
      const errorMsg = error.response?.data?.error || error.message || 'Upload failed';
      setUploadError(errorMsg);
      onUploadError?.(error);
    }
  }, [onUploadSuccess, onUploadError, useEvaluationAPI, documentType, evaluationId]);

  const onDropRejected = useCallback((fileRejections) => {
    const rejection = fileRejections[0];
    let errorMsg = 'File rejected. ';
    
    if (rejection.errors.some(e => e.code === 'file-invalid-type')) {
      errorMsg += 'Only PDF files are accepted.';
    } else if (rejection.errors.some(e => e.code === 'too-many-files')) {
      errorMsg += 'Please upload only one file at a time.';
    } else {
      errorMsg += 'Please try again with a valid PDF file.';
    }
    
    setUploadError(errorMsg);
    onUploadError?.(new Error(errorMsg));
  }, [onUploadError]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxFiles: 1,
  });

  return (
    <div className="space-y-4">
      <div
        {...getRootProps()}
        className={`
          border-2 border-dashed rounded-lg p-8 text-center cursor-pointer
          transition-colors duration-200
          ${isDragActive
            ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
            : 'border-gray-300 dark:border-gray-600 hover:border-gray-400 dark:hover:border-gray-500'
          }
        `}
      >
        <input {...getInputProps()} />
        <Upload className="mx-auto h-12 w-12 text-gray-400 mb-4" />
        {isDragActive ? (
          <p className="text-blue-600 dark:text-blue-400">Drop the PDF here...</p>
        ) : (
          <>
            <p className="text-gray-600 dark:text-gray-300 mb-2">
              Drag & drop a PDF file here, or click to select
            </p>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              Only PDF files are accepted
            </p>
          </>
        )}
      </div>
      {uploadError && (
        <div className="flex items-center gap-2 p-3 bg-red-100 dark:bg-red-900/20 border border-red-300 dark:border-red-800 rounded text-red-700 dark:text-red-400">
          <AlertCircle className="h-5 w-5 flex-shrink-0" />
          <p className="text-sm">{uploadError}</p>
        </div>
      )}
    </div>
  );
}

