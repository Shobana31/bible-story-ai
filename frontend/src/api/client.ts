export type Health = {
  status: 'ok' | 'degraded'
  database: 'ok' | 'unavailable'
  default_translation: string
  ai_provider: string
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`GET ${path} failed with ${response.status}`)
  }
  return (await response.json()) as T
}

export const getHealth = () => apiGet<Health>('/health/')
