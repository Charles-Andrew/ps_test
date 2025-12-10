// services/ragApi.js
// RAG API service layer

import api from './api';

// Knowledge Bases API
export const knowledgeBasesApi = {
  // Create a new knowledge base
  create: async (data) => {
    const response = await api.post('/knowledge-bases/', data);
    return response.data;
  },

  // List all knowledge bases
  list: async () => {
    const response = await api.get('/knowledge-bases/');
    return response.data;
  },

  // Get a specific knowledge base
  get: async (kbId) => {
    const response = await api.get(`/knowledge-bases/${kbId}`);
    return response.data;
  },

  // Update a knowledge base
  update: async (kbId, data) => {
    const response = await api.put(`/knowledge-bases/${kbId}`, data);
    return response.data;
  },

  // Delete a knowledge base
  delete: async (kbId) => {
    await api.delete(`/knowledge-bases/${kbId}`);
  },
};

// RAG Documents API
export const ragDocumentsApi = {
  // Upload a document to a knowledge base
  upload: async (file, kbId) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post(`/rag-documents/?kb_id=${kbId}`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  // List documents (optionally filtered by kb_id)
  list: async (kbId = null) => {
    const url = kbId ? `/rag-documents/?kb_id=${kbId}` : '/rag-documents/';
    const response = await api.get(url);
    return response.data;
  },

  // Get a specific document
  get: async (docId) => {
    const response = await api.get(`/rag-documents/${docId}`);
    return response.data;
  },

  // Delete a document
  delete: async (docId) => {
    await api.delete(`/rag-documents/${docId}`);
  },
};

// Chat API
export const chatApi = {
  // Create a new chat session
  createSession: async (data) => {
    const response = await api.post('/chat/sessions/', data);
    return response.data;
  },

  // List chat sessions (optionally filtered by kb_id)
  listSessions: async (kbId = null) => {
    const url = kbId ? `/chat/sessions/?kb_id=${kbId}` : '/chat/sessions/';
    const response = await api.get(url);
    return response.data;
  },

  // Get a chat session with messages
  getSession: async (sessionId) => {
    const response = await api.get(`/chat/sessions/${sessionId}`);
    return response.data;
  },

  // Send a message in a chat session
  sendMessage: async (sessionId, message) => {
    const response = await api.post(`/chat/sessions/${sessionId}/messages`, {
      message,
    });
    return response.data;
  },

  // Delete a chat session
  deleteSession: async (sessionId) => {
    await api.delete(`/chat/sessions/${sessionId}`);
  },
};

