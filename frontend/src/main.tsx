import './lib/zod-setup'
import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { Toaster } from 'sonner'
import { queryClient } from '@/api/queries'
import { ErrorBoundary } from '@/components/common/error-boundary'
import { App } from './App'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ErrorBoundary>
          <App />
        </ErrorBoundary>
      </BrowserRouter>
      <Toaster
        position="top-center"
        toastOptions={{
          style: {
            background: 'var(--popover)',
            color: 'var(--foreground)',
            borderColor: 'var(--border)',
            fontFamily: 'inherit',
          },
        }}
      />
    </QueryClientProvider>
  </StrictMode>,
)
