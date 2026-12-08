import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { ApiError } from './api/client'
import { AuthProvider } from './auth/AuthContext'
import { Layout, RequireAuth } from './components/Layout'
import { LoginPage, RegisterPage } from './pages/AuthPages'
import HomePage from './pages/HomePage'
import { AssistantPage, NotFoundPage } from './pages/MiscPages'
import { NewStoryPage } from './pages/NewStoryPage'
import { StoriesPage, StoryPage } from './pages/StoryPages'
import { NewWorksheetPage, WorksheetPage, WorksheetsPage } from './pages/WorksheetPages'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Retry network blips, never 4xx answers.
      retry: (count, error) =>
        !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route element={<RequireAuth />}>
                <Route path="/stories" element={<StoriesPage />} />
                <Route path="/stories/new" element={<NewStoryPage />} />
                <Route path="/stories/:id" element={<StoryPage />} />
                <Route path="/worksheets" element={<WorksheetsPage />} />
                <Route path="/worksheets/new" element={<NewWorksheetPage />} />
                <Route path="/worksheets/:id" element={<WorksheetPage />} />
                <Route path="/assistant" element={<AssistantPage />} />
              </Route>
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
