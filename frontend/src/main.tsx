import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'
import { AppRoutes } from './app/AppRoutes'
import { SessionBoundary } from './app/SessionBoundary'
import { queryDefaults } from './api/queryDefaults'
import './index.css'

const client = new QueryClient({
  defaultOptions: {
    queries: queryDefaults,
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
