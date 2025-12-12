// services/api.js

import axios from 'axios';

export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor
api.interceptors.request.use(
  (config) => {
    // If data is FormData, remove default Content-Type to let browser set it with boundary
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
api.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    // Only log non-404 errors (404s are handled gracefully in components)
    if (error.response?.status !== 404) {
      console.error('API Error:', error.response?.data || error.message);
    }
    return Promise.reject(error);
  }
);

// API methods
export const documentAPI = {
  upload: (file, documentType = null) => {
    const formData = new FormData();
    formData.append('file', file);
    // Request interceptor will handle Content-Type automatically for FormData
    // Add document_type as query parameter if provided
    const url = documentType 
      ? `/documents/?document_type=${documentType}`
      : '/documents/';
    return api.post(url, formData);
  },
  
  list: () => api.get('/documents/'),
  
  get: (id) => api.get(`/documents/${id}`),
  
  delete: (id) => api.delete(`/documents/${id}`),
};

export const jobAPI = {
  create: (data) => api.post('/jobs/', data),
  
  get: (id) => api.get(`/jobs/${id}`),
  
  list: () => api.get('/jobs/'),
  
  getByDocument: (documentId, status = null) => {
    const params = new URLSearchParams();
    params.append('document_id', documentId);
    if (status) {
      params.append('status', status);
    }
    return api.get(`/jobs/?${params.toString()}`);
  },
  
  update: (id, data) => api.patch(`/jobs/${id}`, data),
  
  delete: (id) => api.delete(`/jobs/${id}`),
  
  download: (id) => api.get(`/jobs/${id}/download`, {
    responseType: 'blob',
  }),
};

export const evaluationDocumentAPI = {
  upload: (file, documentType = null, evaluationId = null) => {
    const formData = new FormData();
    formData.append('file', file);
    // Request interceptor will handle Content-Type automatically for FormData
    // Add document_type and evaluation_id as query parameters if provided
    const params = new URLSearchParams();
    if (documentType) {
      params.append('document_type', documentType);
    }
    if (evaluationId) {
      params.append('evaluation_id', evaluationId);
    }
    const queryString = params.toString();
    const url = queryString 
      ? `/evaluation-documents/?${queryString}`
      : '/evaluation-documents/';
    return api.post(url, formData);
  },
  
  list: (documentType = null) => {
    const url = documentType 
      ? `/evaluation-documents/?document_type=${documentType}`
      : '/evaluation-documents/';
    return api.get(url);
  },
  
  get: (id) => api.get(`/evaluation-documents/${id}`),
  
  delete: (id) => api.delete(`/evaluation-documents/${id}`),
};

export const evaluationAPI = {
  create: (data) => api.post('/document-evaluations/', data),
  
  get: (id) => api.get(`/document-evaluations/${id}`),
  
  getActive: () => api.get('/document-evaluations/active'),
  
  list: (skip = 0, limit = 100) => api.get(`/document-evaluations/?skip=${skip}&limit=${limit}`),
  
  getCriteria: (id) => api.get(`/document-evaluations/${id}/criteria`),
  
  retry: (id) => api.post(`/document-evaluations/${id}/retry`),
  
  reanalyze: (id) => api.post(`/document-evaluations/${id}/reanalyze`),
  
  delete: (id) => api.delete(`/document-evaluations/${id}`),
};

export default api;

