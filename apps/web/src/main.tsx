import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'
import '@/styles/globals.css'
import '@/styles/enterprise.css'

let theme = window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
try {
  const saved = localStorage.getItem('trustsetu-theme')
  if (saved === 'light' || saved === 'dark') theme = saved
} catch { /* Use the system preference when storage is unavailable. */ }
document.documentElement.dataset.theme = theme

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
)
