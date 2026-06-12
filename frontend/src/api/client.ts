// Typed client for the HyperNovelTranslator backend API.
// Base path is relative ("/api"): proxied by Vite in dev, same-origin in prod.

const BASE = '/api'

export interface Health {
  status: string
  name: string
  version: string
}

export interface ProjectInfo {
  path: string
  title: string
  source_lang: string
  target_lang: string
  created_at: string
  updated_at: string
}

export interface RecentProjectInfo {
  path: string
  title: string | null
  last_opened: string
}

export interface ProjectCreate {
  path: string
  title: string
  source_lang: string
  target_lang: string
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!resp.ok) {
    let detail = resp.statusText
    try {
      const body = await resp.json()
      if (body?.detail) detail = body.detail
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(resp.status, detail)
  }
  if (resp.status === 204) return undefined as T
  return (await resp.json()) as T
}

export const getHealth = () => request<Health>('/health')

export const listRecent = () => request<RecentProjectInfo[]>('/projects/recent')

export const getCurrent = () => request<ProjectInfo>('/projects/current')

export const createProject = (data: ProjectCreate) =>
  request<ProjectInfo>('/projects', { method: 'POST', body: JSON.stringify(data) })

export const openProject = (path: string) =>
  request<ProjectInfo>('/projects/open', { method: 'POST', body: JSON.stringify({ path }) })

export const closeProject = () =>
  request<void>('/projects/close', { method: 'POST' })

// --- Providers ---

export type ProviderType =
  | 'openai'
  | 'claude'
  | 'gemini'
  | 'deepseek'
  | 'mistral'
  | 'openrouter'
  | 'ollama'

export interface ProviderInfo {
  id: number
  provider_type: ProviderType
  name: string
  base_url: string | null
  default_model: string | null
  enabled: boolean
  has_key: boolean
}

export interface ProviderCreate {
  provider_type: ProviderType
  name: string
  base_url?: string | null
  default_model?: string | null
  enabled?: boolean
  api_key?: string | null
}

export interface ProviderTestResult {
  ok: boolean
  status: number | null
  detail: string
  model_count: number | null
}

export const PROVIDER_LABELS: Record<ProviderType, string> = {
  openai: 'OpenAI',
  claude: 'Claude (Anthropic)',
  gemini: 'Gemini (Google)',
  deepseek: 'DeepSeek',
  mistral: 'Mistral',
  openrouter: 'OpenRouter',
  ollama: 'Ollama (локально)',
}

export const listProviders = () => request<ProviderInfo[]>('/providers')

export const createProvider = (data: ProviderCreate) =>
  request<ProviderInfo>('/providers', { method: 'POST', body: JSON.stringify(data) })

export const deleteProvider = (id: number) =>
  request<void>(`/providers/${id}`, { method: 'DELETE' })

export const testProvider = (id: number) =>
  request<ProviderTestResult>(`/providers/${id}/test`, { method: 'POST' })

// --- Import / outline ---

export interface ImportResult {
  chapters: number
  segments: number
}

export interface ChapterOutline {
  id: number
  position: number
  title: string | null
  segment_count: number
}

export const importDocument = (path: string) =>
  request<ImportResult>('/projects/import', {
    method: 'POST',
    body: JSON.stringify({ path }),
  })

export const getOutline = () => request<ChapterOutline[]>('/projects/outline')
