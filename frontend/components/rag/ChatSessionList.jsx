'use client'

import { useState, useEffect } from 'react';
import { chatApi } from '@/services/ragApi';
import { MessageSquare, Plus, Trash2, Loader2 } from 'lucide-react';
import ConfirmationModal from '@/components/ConfirmationModal';

export default function ChatSessionList({ kbId, selectedSessionId, onSelectSession, onCreateSession }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [sessionToDelete, setSessionToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (kbId) {
      loadSessions();
    }
  }, [kbId]);

  const loadSessions = async () => {
    if (!kbId) return;
    
    try {
      setLoading(true);
      const data = await chatApi.listSessions(kbId);
      setSessions(data);
    } catch (error) {
      console.error('Failed to load chat sessions:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!sessionToDelete) return;

    try {
      setDeleting(true);
      await chatApi.deleteSession(sessionToDelete.id);
      await loadSessions();
      if (selectedSessionId === sessionToDelete.id) {
        onSelectSession(null);
      }
      setDeleteModalOpen(false);
      setSessionToDelete(null);
    } catch (error) {
      console.error('Failed to delete session:', error);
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
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white">Chat Sessions</h3>
        <button
          onClick={onCreateSession}
          className="flex items-center gap-2 px-3 py-1.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm"
        >
          <Plus className="h-4 w-4" />
          New Chat
        </button>
      </div>

      {sessions.length === 0 ? (
        <div className="text-center py-8 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
          <MessageSquare className="h-10 w-10 text-gray-400 mx-auto mb-3" />
          <p className="text-sm text-gray-600 dark:text-gray-400">No chat sessions yet</p>
        </div>
      ) : (
        <div className="space-y-2">
          {sessions.map((session) => (
            <div
              key={session.id}
              className={`flex items-center justify-between p-3 rounded-lg border-2 transition-all cursor-pointer ${
                selectedSessionId === session.id
                  ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
                  : 'border-gray-200 dark:border-gray-700 hover:border-blue-300 dark:hover:border-blue-600 bg-white dark:bg-gray-800'
              }`}
              onClick={() => onSelectSession(session.id)}
            >
              <div className="flex items-center gap-2 flex-1 min-w-0">
                <MessageSquare className="h-4 w-4 text-gray-500 flex-shrink-0" />
                <span className="text-sm font-medium text-gray-900 dark:text-white truncate">
                  {session.title || 'Untitled Chat'}
                </span>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setSessionToDelete(session);
                  setDeleteModalOpen(true);
                }}
                className="p-1 text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20 rounded flex-shrink-0"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}

      <ConfirmationModal
        isOpen={deleteModalOpen}
        onClose={() => {
          setDeleteModalOpen(false);
          setSessionToDelete(null);
        }}
        onConfirm={handleDelete}
        title="Delete Chat Session"
        message={`Are you sure you want to delete "${sessionToDelete?.title || 'this chat session'}"?`}
        confirmText="Delete"
        confirmButtonClass="bg-red-600 hover:bg-red-700"
        isLoading={deleting}
      />
    </div>
  );
}

