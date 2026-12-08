// One function per backend endpoint the app uses.

import { api } from './client'
import type {
  AgeGroup,
  CuratedStory,
  Health,
  PageSize,
  Paginated,
  ReferenceCheck,
  RegisterRequest,
  Story,
  StoryGenerateRequest,
  StoryListItem,
  Tokens,
  Translation,
  User,
  Worksheet,
  WorksheetType,
  WorksheetUpdate,
} from './types'

export const getHealth = () => api<Health>('/health/', { auth: false })

// --- auth --------------------------------------------------------------------
export const login = (email: string, password: string) =>
  api<Tokens>('/auth/login/', { method: 'POST', body: { email, password }, auth: false })
export const register = (data: RegisterRequest) =>
  api<User>('/auth/register/', { method: 'POST', body: data, auth: false })
export const getMe = () => api<User>('/auth/me/')

// --- reference data ------------------------------------------------------------
export const getAgeGroups = () => api<AgeGroup[]>('/age-groups/', { auth: false })
export const getTranslations = () => api<Translation[]>('/bible/translations/', { auth: false })
export const getCuratedStories = () => api<CuratedStory[]>('/bible/stories/', { auth: false })
export const checkReference = (reference: string) =>
  api<ReferenceCheck>('/bible/references/check/', { query: { reference }, auth: false })

// --- stories -------------------------------------------------------------------
export interface StoryFilters {
  search?: string
  age_group?: string
  translation?: string
  page?: number
}
export const listStories = (filters: StoryFilters = {}) =>
  api<Paginated<StoryListItem>>('/stories/', { query: { ...filters } })
export const getStory = (id: number) => api<Story>(`/stories/${id}/`)
export const generateStory = (data: StoryGenerateRequest) =>
  api<Story>('/stories/generate/', { method: 'POST', body: data })
export const deleteStory = (id: number) => api<void>(`/stories/${id}/`, { method: 'DELETE' })

// --- worksheets ------------------------------------------------------------------
export interface WorksheetFilters {
  story?: number
  worksheet_type?: WorksheetType
  page?: number
}
export const listWorksheets = (filters: WorksheetFilters = {}) =>
  api<Paginated<Worksheet>>('/worksheets/', { query: { ...filters } })
export const getWorksheet = (id: number) => api<Worksheet>(`/worksheets/${id}/`)
export const generateWorksheet = (
  story: number,
  worksheetType: WorksheetType,
  includeAnswerKey = true,
) =>
  api<Worksheet>('/worksheets/generate/', {
    method: 'POST',
    body: { story, worksheet_type: worksheetType, include_answer_key: includeAnswerKey },
  })
export const updateWorksheet = (id: number, data: WorksheetUpdate) =>
  api<Worksheet>(`/worksheets/${id}/`, { method: 'PATCH', body: data })
export const deleteWorksheet = (id: number) => api<void>(`/worksheets/${id}/`, { method: 'DELETE' })
export const worksheetPdf = (id: number, pageSize: PageSize) =>
  api<Blob>(`/worksheets/${id}/pdf/`, {
    method: 'POST',
    query: { page_size: pageSize },
    blob: true,
  })
