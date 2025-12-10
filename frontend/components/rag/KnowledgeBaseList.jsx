'use client'

import { useState, useEffect } from 'react';
import { knowledgeBasesApi } from '@/services/ragApi';
import { BookOpen, Plus, Trash2, MessageSquare, FileText, Loader2 } from 'lucide-react';
import KnowledgeBaseForm from './KnowledgeBaseForm';
import ConfirmationModal from '@/components/ConfirmationModal';

export default function KnowledgeBaseList({ onSelectKB, selectedKBId }) {
  const [kbs, setKbs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [kbToDelete, setKbToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    loadKnowledgeBases();
  }, []);

  const loadKnowledgeBases = async () => {
    try {
      setLoading(true);
      const data = await knowledgeBasesApi.list();
      setKbs(data);
    } catch (error) {
      console.error('Failed to load knowledge bases:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (kbData) => {
    try {
      await knowledgeBasesApi.create(kbData);
      await loadKnowledgeBases();
      setShowForm(false);
    } catch (error) {
      console.error('Failed to create knowledge base:', error);
      throw error;
    }
  };

  const handleDelete = async () => {
    if (!kbToDelete) return;
    
    try {
      setDeleting(true);
      await knowledgeBasesApi.delete(kbToDelete.id);
      await loadKnowledgeBases();
      if (selectedKBId === kbToDelete.id) {
        onSelectKB(null);
      }
      setDeleteModalOpen(false);
      setKbToDelete(null);
    } catch (error) {
      console.error('Failed to delete knowledge base:', error);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-gray-900 dark:text-white">Knowledge Bases</h2>
        <button
          onClick={() => setShowForm(true)}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
        >
          <Plus className="h-4 w-4" />
          New Knowledge Base
        </button>
      </div>

      {showForm && (
        <KnowledgeBaseForm
          onSubmit={handleCreate}
          onCancel={() => setShowForm(false)}
        />
      )}

      {kbs.length === 0 ? (
        <div className="text-center py-12 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
          <BookOpen className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <p className="text-gray-600 dark:text-gray-400">No knowledge bases yet</p>
          <p className="text-sm text-gray-500 dark:text-gray-500 mt-2">
            Create your first knowledge base to get started
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {kbs.map((kb) => (
            <div
              key={kb.id}
              className={`p-6 bg-white dark:bg-gray-800 rounded-lg border-2 transition-all cursor-pointer ${
                selectedKBId === kb.id
                  ? 'border-blue-500 shadow-lg'
                  : 'border-gray-200 dark:border-gray-700 hover:border-blue-300 dark:hover:border-blue-600'
              }`}
              onClick={() => onSelectKB(kb)}
            >
              <div className="flex items-start justify-between mb-3">
                <BookOpen className="h-6 w-6 text-blue-600 dark:text-blue-400" />
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    setKbToDelete(kb);
                    setDeleteModalOpen(true);
                  }}
                  className="p-1 text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20 rounded"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              <h3 className="font-semibold text-gray-900 dark:text-white mb-2">{kb.name}</h3>
              {kb.description && (
                <p className="text-sm text-gray-600 dark:text-gray-400 mb-3 line-clamp-2">
                  {kb.description}
                </p>
              )}
              <div className="flex items-center gap-4 text-xs text-gray-500 dark:text-gray-400">
                <div className="flex items-center gap-1">
                  <FileText className="h-3 w-3" />
                  <span>Documents</span>
                </div>
                <div className="flex items-center gap-1">
                  <MessageSquare className="h-3 w-3" />
                  <span>Chats</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmationModal
        isOpen={deleteModalOpen}
        onClose={() => {
          setDeleteModalOpen(false);
          setKbToDelete(null);
        }}
        onConfirm={handleDelete}
        title="Delete Knowledge Base"
        message={
          <div className="space-y-3">
            <p className="font-medium text-gray-900 dark:text-white">
              Are you sure you want to delete <span className="font-semibold">"{kbToDelete?.name}"</span>?
            </p>
            <p className="text-sm text-gray-700 dark:text-gray-300">
              This action cannot be undone. The following will be permanently deleted:
            </p>
            <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-1.5 list-disc list-inside ml-2">
              <li>All uploaded documents (PDF files)</li>
              <li>All document chunks and metadata</li>
              <li>All vector embeddings in Pinecone</li>
              <li>All chat sessions</li>
              <li>All chat messages and conversation history</li>
              <li>The knowledge base configuration</li>
            </ul>
            <p className="text-sm font-medium text-red-600 dark:text-red-400 pt-2">
              This will permanently remove all data associated with this knowledge base.
            </p>
          </div>
        }
        confirmText="Delete Permanently"
        confirmButtonClass="bg-red-600 hover:bg-red-700"
        isLoading={deleting}
      />
    </div>
  );
}

