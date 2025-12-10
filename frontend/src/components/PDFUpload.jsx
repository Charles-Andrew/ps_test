// src/components/PDFUpload.jsx

import { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, FileText } from 'lucide-react';
import { documentAPI } from '../services/api';

export default function PDFUpload({ onUploadSuccess, onUploadError }) {
  const onDrop = useCallback(async (acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;

    try {
      const response = await documentAPI.upload(file);
      onUploadSuccess?.(response.data);
    } catch (error) {
      onUploadError?.(error);
    }
  }, [onUploadSuccess, onUploadError]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxFiles: 1,
  });

  return (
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
  );
}

