import axios, { type AxiosError } from 'axios';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string) || 'http://localhost:8000';
export const WS_BASE_URL = (import.meta.env.VITE_WS_BASE_URL as string) || API_BASE_URL.replace(/^http/, 'ws');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

apiClient.interceptors.request.use((config) => {
  const apiKey = (import.meta.env.VITE_API_KEY as string | undefined) || undefined;
  const token = typeof window !== 'undefined' ? window.localStorage.getItem('fraud_api_token') : null;
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  } else if (apiKey && !config.headers['X-API-Key']) {
    config.headers['X-API-Key'] = apiKey;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: string }>) => {
    const errorMsg = error.response?.data?.detail || error.message || 'An unexpected network error occurred';
    console.error(`[API Error] ${error.config?.method?.toUpperCase()} ${error.config?.url}:`, errorMsg);
    return Promise.reject(new Error(errorMsg));
  }
);
