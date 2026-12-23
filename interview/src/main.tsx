import '@fontsource-variable/inter';
import './index.css';

import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';

import App from './App';
import ErrorBoundary from './components/ErrorBoundary';
import { ApiError } from './lib/api';
import { ToastProvider } from './lib/toast';

const client: QueryClient = new QueryClient({
  queryCache: new QueryCache({
    // The session ended while the page was open: go back to the sign-in screen.
    onError: (error) => { if (error instanceof ApiError && error.status === 401) client.setQueryData(['me'], null); },
  }),
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      // A refusal won't change by asking again; only retry when the server had a problem.
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary><QueryClientProvider client={client}>
      <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, '') || undefined}>
        <ToastProvider><App /></ToastProvider>
      </BrowserRouter>
    </QueryClientProvider></ErrorBoundary>
  </StrictMode>,
);
