'use client'

import { useState, useEffect } from 'react';
import { ragDocumentsApi } from '@/services/ragApi';
import { FileText, Trash2, Loader2, CheckCircle2, XCircle, Clock } from 'lucide-react';
import ConfirmationModal from '@/components/ConfirmationModal';

export default function DocumentList({ kbId }) {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [docToDelete, setDocToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (kbId) {
      loadDocuments();
      // Poll for status updates
      const interval = setInterval(loadDocuments, 5000);
      return () => clearInterval(interval);
    }
  }, [kbId]);

  const loadDocuments = async () => {
    if (!kbId) return;
    
    try {
      setLoading(true);
      const data = await ragDocumentsApi.list(kbId);
      setDocuments(data);
    } catch (error) {
      console.error('Failed to load documents:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!docToDelete) return;

    try {
      setDeleting(true);
      await ragDocumentsApi.delete(docToDelete.id);
      await loadDocuments();
      setDeleteModalOpen(false);
      setDocToDelete(null);
    } catch (error) {
      console.error('Failed to delete document:', error);
    } finally {
      setDeleting(false);
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'completed':
        return <CheckCircle2 className="h-5 w-5 text-green-600" />;
      case 'failed':
        return <XCircle className="h-5 w-5 text-red-600" />;
      case 'processing':
        return <Loader2 className="h-5 w-5 text-blue-600 animate-spin" />;
      default:
        return <Clock className="h-5 w-5 text-gray-400" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-800 dark:bg-green-900/20 dark:text-green-400';
      case 'failed':
        return 'bg-red-100 text-red-800 dark:bg-red-900/20 dark:text-red-400';
      case 'processing':
        return 'bg-blue-100 text-blue-800 dark:bg-blue-900/20 dark:text-blue-400';
      default:
        return 'bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-400';
    }
  };

  if (loading && documents.length === 0) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <div className="text-center py-12 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
        <FileText className="h-12 w-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600 dark:text-gray-400">No documents yet</p>
        <p className="text-sm text-gray-500 dark:text-gray-500 mt-2">
          Upload documents to this knowledge base
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white">Documents</h3>
      <div className="space-y-2">
        {documents.map((doc) => (
          <div
            key={doc.id}
            className="flex items-center justify-between p-4 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700"
          >
            <div className="flex items-center gap-3 flex-1">
              <FileText className="h-5 w-5 text-gray-500" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 dark:text-white truncate">
                  {doc.original_filename}
                </p>
                <div className="flex items-center gap-3 mt-1">
                  <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${getStatusColor(doc.status)}`}>
                    {getStatusIcon(doc.status)}
                    {doc.status}
                  </span>
                  {doc.status === 'completed' && doc.total_chunks > 0 && (
                    <span className="text-xs text-gray-500 dark:text-gray-400">
                      {doc.total_chunks} chunks
                    </span>
                  )}
                </div>
                {doc.error_message && (
                  <p className="text-xs text-red-600 dark:text-red-400 mt-1">
                    {doc.error_message}
                  </p>
                )}
              </div>
            </div>
            <button
              onClick={() => {
                setDocToDelete(doc);
                setDeleteModalOpen(true);
              }}
              className="p-2 text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20 rounded transition-colors"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>

      <ConfirmationModal
        isOpen={deleteModalOpen}
        onClose={() => {
          setDeleteModalOpen(false);
          setDocToDelete(null);
        }}
        onConfirm={handleDelete}
        title="Delete Document"
        message={`Are you sure you want to delete "${docToDelete?.original_filename}"?`}
        confirmText="Delete"
        confirmButtonClass="bg-red-600 hover:bg-red-700"
        isLoading={deleting}
      />
    </div>
  );
}

