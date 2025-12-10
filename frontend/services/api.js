// services/api.js

import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor
api.interceptors.request.use(
  (config) => {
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
    console.error('API Error:', error.response?.data || error.message);
    return Promise.reject(error);
  }
);

// API methods
export const documentAPI = {
  upload: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/documents/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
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

export default api;

