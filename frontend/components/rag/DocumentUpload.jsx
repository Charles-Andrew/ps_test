'use client'

import { useState } from 'react';
import { Upload, FileText, Loader2, CheckCircle2, XCircle } from 'lucide-react';
import { ragDocumentsApi } from '@/services/ragApi';

export default function DocumentUpload({ kbId, onUploadSuccess }) {
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);

  const handleFileSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      if (!file.name.endsWith('.pdf')) {
        alert('Please select a PDF file');
        return;
      }
      setSelectedFile(file);
      setUploadStatus(null);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile || !kbId) return;

    try {
      setUploading(true);
      setUploadStatus({ type: 'uploading', message: 'Uploading document...' });
      
      const document = await ragDocumentsApi.upload(selectedFile, kbId);
      
      setUploadStatus({ type: 'success', message: 'Document uploaded successfully!' });
      setSelectedFile(null);
      
      if (onUploadSuccess) {
        onUploadSuccess(document);
      }

      // Reset status after 3 seconds
      setTimeout(() => {
        setUploadStatus(null);
      }, 3000);
    } catch (error) {
      console.error('Upload error:', error);
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'Failed to upload document'
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="p-6 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
        Upload Document
      </h3>

      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Select PDF File
          </label>
          <div className="flex items-center gap-4">
            <label className="flex-1 cursor-pointer">
              <input
                type="file"
                accept=".pdf"
                onChange={handleFileSelect}
                className="hidden"
                disabled={uploading}
              />
              <div className="flex items-center gap-2 px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 hover:bg-gray-50 dark:hover:bg-gray-600 transition-colors">
                <FileText className="h-5 w-5 text-gray-500" />
                <span className="text-sm text-gray-700 dark:text-gray-300">
                  {selectedFile ? selectedFile.name : 'Choose PDF file'}
                </span>
              </div>
            </label>
            {selectedFile && (
              <button
                onClick={handleUpload}
                disabled={uploading}
                className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {uploading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload className="h-4 w-4" />
                    Upload
                  </>
                )}
              </button>
            )}
          </div>
        </div>

        {uploadStatus && (
          <div
            className={`flex items-center gap-2 p-3 rounded-lg ${
              uploadStatus.type === 'success'
                ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400'
                : uploadStatus.type === 'error'
                ? 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400'
                : 'bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400'
            }`}
          >
            {uploadStatus.type === 'success' && <CheckCircle2 className="h-5 w-5" />}
            {uploadStatus.type === 'error' && <XCircle className="h-5 w-5" />}
            {uploadStatus.type === 'uploading' && <Loader2 className="h-5 w-5 animate-spin" />}
            <span className="text-sm">{uploadStatus.message}</span>
          </div>
        )}

        <p className="text-xs text-gray-500 dark:text-gray-400">
          Documents will be processed asynchronously. Processing may take a few minutes depending on file size.
        </p>
      </div>
    </div>
  );
}

