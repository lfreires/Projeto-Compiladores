import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'
import { AppRoutes } from './app/AppRoutes'
import { SessionBoundary } from './app/SessionBoundary'
import { ApiError } from './api/errors'
import './index.css'

const client = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 1,
      staleTime: 5_000,
    },
  },
})
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <SessionBoundary>
          <AppRoutes />
        </SessionBoundary>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
