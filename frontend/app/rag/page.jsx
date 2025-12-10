'use client'

import { useState } from 'react';
import KnowledgeBaseList from '@/components/rag/KnowledgeBaseList';
import DocumentUpload from '@/components/rag/DocumentUpload';
import DocumentList from '@/components/rag/DocumentList';
import ChatSessionList from '@/components/rag/ChatSessionList';
import ChatInterface from '@/components/rag/ChatInterface';
import { chatApi } from '@/services/ragApi';
import { MessageSquare, FileText, ArrowLeft } from 'lucide-react';

export default function RAGPage() {
  const [selectedKBId, setSelectedKBId] = useState(null);
  const [selectedSessionId, setSelectedSessionId] = useState(null);
  const [view, setView] = useState('knowledge-bases'); // 'knowledge-bases', 'documents', 'chat'

  const handleCreateSession = async () => {
    if (!selectedKBId) return;

    try {
      const session = await chatApi.createSession({ kb_id: selectedKBId });
      setSelectedSessionId(session.id);
      setView('chat');
    } catch (error) {
      console.error('Failed to create session:', error);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <div className="container mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
            RAG Document Chat Assistant
          </h1>
          <p className="text-gray-600 dark:text-gray-400 mb-4">
            Upload documents to knowledge bases and chat with them using AI
          </p>
          {selectedKBId && (
            <button
              onClick={() => {
                setSelectedKBId(null);
                setSelectedSessionId(null);
                setView('knowledge-bases');
              }}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Knowledge Bases
            </button>
          )}
        </div>

        {!selectedKBId ? (
          <KnowledgeBaseList
            onSelectKB={(kb) => {
              setSelectedKBId(kb?.id || null);
              if (kb) {
                setView('documents');
              }
            }}
            selectedKBId={selectedKBId}
          />
        ) : (
          <div className="space-y-6">
            {/* Navigation Tabs */}
            <div className="flex gap-2 border-b border-gray-200 dark:border-gray-700">
              <button
                onClick={() => setView('documents')}
                className={`px-4 py-2 font-medium transition-colors ${
                  view === 'documents'
                    ? 'text-blue-600 dark:text-blue-400 border-b-2 border-blue-600 dark:border-blue-400'
                    : 'text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200'
                }`}
              >
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4" />
                  Documents
                </div>
              </button>
              <button
                onClick={() => setView('chat')}
                className={`px-4 py-2 font-medium transition-colors ${
                  view === 'chat'
                    ? 'text-blue-600 dark:text-blue-400 border-b-2 border-blue-600 dark:border-blue-400'
                    : 'text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200'
                }`}
              >
                <div className="flex items-center gap-2">
                  <MessageSquare className="h-4 w-4" />
                  Chat
                </div>
              </button>
            </div>

            {/* Content */}
            {view === 'documents' && (
              <div className="space-y-6">
                <DocumentUpload
                  kbId={selectedKBId}
                  onUploadSuccess={() => {
                    // Refresh document list
                  }}
                />
                <DocumentList kbId={selectedKBId} />
              </div>
            )}

            {view === 'chat' && (
              <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
                <div className="lg:col-span-1">
                  <ChatSessionList
                    kbId={selectedKBId}
                    selectedSessionId={selectedSessionId}
                    onSelectSession={(sessionId) => {
                      setSelectedSessionId(sessionId);
                    }}
                    onCreateSession={handleCreateSession}
                  />
                </div>
                <div className="lg:col-span-3">
                  {selectedSessionId ? (
                    <div className="h-[600px]">
                      <ChatInterface sessionId={selectedSessionId} kbId={selectedKBId} />
                    </div>
                  ) : (
                    <div className="h-[600px] flex items-center justify-center bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                    <div className="text-center">
                      <MessageSquare className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                      <p className="text-gray-600 dark:text-gray-400">
                        Select a chat session or create a new one
                      </p>
                    </div>
                  </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

