// HTTP client for the Django API: JSON in and out, JWT bearer auth with one
// automatic token refresh, and errors that keep the backend's field messages.

import type { Tokens } from './types'

const ACCESS_KEY = 'bsa.access'
const REFRESH_KEY = 'bsa.refresh'

type FieldErrors = Record<string, string[]>

export class ApiError extends Error {
  readonly status: number
  readonly fields: FieldErrors
  readonly aiRequestId?: number

  constructor(status: number, body: unknown) {
    const data = (body && typeof body === 'object' ? body : {}) as Record<string, unknown>
    super(ApiError.describe(status, data))
    this.name = 'ApiError'
    this.status = status
    this.fields = ApiError.fieldsOf(data)
    this.aiRequestId = typeof data.ai_request_id === 'number' ? data.ai_request_id : undefined
  }

  /** The message for one form field, if the backend sent one. */
  field(name: string): string | undefined {
    return this.fields[name]?.join(' ')
  }

  private static fieldsOf(data: Record<string, unknown>): FieldErrors {
    const fields: FieldErrors = {}
    for (const [key, value] of Object.entries(data)) {
      if (key === 'detail' || key === 'ai_request_id') continue
      fields[key] = Array.isArray(value) ? value.map(String) : [String(value)]
    }
    return fields
  }

  private static describe(status: number, data: Record<string, unknown>): string {
    if (typeof data.detail === 'string') return data.detail
    if (status === 0) return 'Cannot reach the server. Is the backend running on port 8001?'
    if (status === 429) return 'Too many generations for now. Please wait a little and try again.'
    const first = Object.values(ApiError.fieldsOf(data))[0]
    if (first?.length) return first.join(' ')
    return `Request failed (${status}).`
  }
}

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  save(t: Partial<Tokens>) {
    if (t.access) localStorage.setItem(ACCESS_KEY, t.access)
    if (t.refresh) localStorage.setItem(REFRESH_KEY, t.refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

/** Called when the session can't be refreshed, so the app can show the login page. */
let onSessionExpired: () => void = () => {}
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
  query?: Record<string, string | number | undefined>
  /** Return the raw Blob (for PDFs) instead of parsed JSON. */
  blob?: boolean
  auth?: boolean
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const qs = params.toString()
  return `/api${path}${qs ? `?${qs}` : ''}`
}

async function send(path: string, options: RequestOptions, access: string | null) {
  const headers: Record<string, string> = {
    Accept: options.blob ? 'application/pdf' : 'application/json',
  }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (access && options.auth !== false) headers.Authorization = `Bearer ${access}`
  try {
    return await fetch(buildUrl(path, options.query), {
      method: options.method ?? 'GET',
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    })
  } catch {
    throw new ApiError(0, {})
  }
}

let refreshing: Promise<boolean> | null = null

/** Swap the refresh token for a new access token; concurrent 401s share one refresh. */
async function refreshAccess(): Promise<boolean> {
  const refresh = tokens.refresh
  if (!refresh) return false
  refreshing ??= (async () => {
    const response = await send(
      '/auth/refresh/',
      { method: 'POST', body: { refresh }, auth: false },
      null,
    )
    if (!response.ok) return false
    tokens.save(await response.json())
    return true
  })().finally(() => {
    refreshing = null
  })
  return refreshing
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options, tokens.access)

  if (response.status === 401 && options.auth !== false && tokens.refresh) {
    if (await refreshAccess()) {
      response = await send(path, options, tokens.access)
    } else {
      tokens.clear()
      onSessionExpired()
    }
  }

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new ApiError(response.status, body)
  }
  if (options.blob) return (await response.blob()) as T
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}
