import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import { AuthProvider } from './lib/auth';
import { ApiError } from './lib/api';
import { ToastProvider } from './components/UI';
import './styles.css';
import { hasPendingMetadata } from './lib/localization';

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 30000, refetchInterval: query => hasPendingMetadata(query.state.data) ? 2000 : false, refetchOnWindowFocus: false, retry: (attempt, error) => attempt < 1 && !(error instanceof ApiError && [401, 404, 409, 422, 429].includes(error.status)) }, mutations: { retry: false } } });
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><QueryClientProvider client={queryClient}><BrowserRouter><ToastProvider><AuthProvider><App /></AuthProvider></ToastProvider></BrowserRouter></QueryClientProvider></React.StrictMode>);
