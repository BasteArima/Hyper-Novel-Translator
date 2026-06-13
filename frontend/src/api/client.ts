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

// --- Auto-update (Stage 7.6) ---

export interface UpdateInfo {
  current: string
  latest: string | null
  update_available: boolean
  url: string | null
}

export const checkUpdate = () => request<UpdateInfo>('/update/check')

export const listRecent = () => request<RecentProjectInfo[]>('/projects/recent')

export const getCurrent = () => request<ProjectInfo>('/projects/current')

export const createProject = (data: ProjectCreate) =>
  request<ProjectInfo>('/projects', { method: 'POST', body: JSON.stringify(data) })

export const openProject = (path: string) =>
  request<ProjectInfo>('/projects/open', { method: 'POST', body: JSON.stringify({ path }) })

export const closeProject = () =>
  request<void>('/projects/close', { method: 'POST' })

// --- Backups (Stage 7.3) ---

export interface BackupEntry {
  path: string
  name: string
}

export const createBackup = () =>
  request<{ path: string }>('/projects/backup', { method: 'POST' })

export const listBackups = () => request<BackupEntry[]>('/projects/backups')

export const restoreBackup = (path: string) =>
  request<ProjectInfo>('/projects/restore', { method: 'POST', body: JSON.stringify({ path }) })

// --- Sync conflict status (Stage 7.4) ---

export interface ForeignLock {
  host: string
  opened_at: string
}

export const getSyncStatus = () =>
  request<{ foreign_lock: ForeignLock | null }>('/projects/sync-status')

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

// --- Batch import (Stage 5.7) ---

export interface FileImportResult {
  path: string
  ok: boolean
  chapters: number
  segments: number
  error: string | null
}

export const importBatch = (paths: string[], folder: string | null = null) =>
  request<FileImportResult[]>('/projects/import-batch', {
    method: 'POST',
    body: JSON.stringify({ paths, folder }),
  })

// --- OCR (Stage 5.6) ---

export interface OcrEngineInfo {
  name: string
  available: boolean
}

export interface OcrStatus {
  status: string
  done: number
  total: number
  chapters: number
  segments: number
  error: string | null
}

export const listOcrEngines = () => request<OcrEngineInfo[]>('/ocr/engines')

export const startOcrImport = (path: string, engine: string | null) =>
  request<{ job_id: number }>('/ocr/import', {
    method: 'POST',
    body: JSON.stringify({ path, engine }),
  })

export const cancelOcrImport = (jobId: number) =>
  request<{ cancelled: boolean }>(`/ocr/import/${jobId}/cancel`, { method: 'POST' })

export const ocrEventsUrl = (jobId: number) => `/api/ocr/import/${jobId}/events`

export const exportDocument = (path: string) =>
  request<{ path: string }>('/projects/export', {
    method: 'POST',
    body: JSON.stringify({ path }),
  })

export interface OverlayReport {
  path: string
  pages: number
  blocks_translated: number
  overflow_blocks: number
  untranslated_left: number
}

export const exportOverlay = (source_pdf: string, path: string, mode: 'shrink' | 'spill') =>
  request<OverlayReport>('/projects/export-overlay', {
    method: 'POST',
    body: JSON.stringify({ source_pdf, path, mode }),
  })

// --- Editor: segments, edits, translation runs ---

export interface SegmentView {
  id: number
  position: number
  kind: string
  source_text: string
  status: string
  translation: string | null
  translation_id: number | null
  comment_count: number
}

export interface RunStatus {
  status: string
  segments_total: number
  segments_done: number
  prompt_tokens: number
  completion_tokens: number
  cost: number
  current_chapter_id: number | null
  error: string | null
}

export interface StartRunRequest {
  scope: 'book' | 'chapter' | 'segment'
  target_id?: number | null
  provider_id: number
  model: string
  fallback_provider_id?: number | null
  fallback_model?: string | null
}

export const getChapterSegments = (chapterId: number) =>
  request<SegmentView[]>(`/chapters/${chapterId}/segments`)

export const saveTranslation = (segmentId: number, content: string) =>
  request<SegmentView>(`/segments/${segmentId}/translation`, {
    method: 'PUT',
    body: JSON.stringify({ content }),
  })

// --- Version history (Stage 6.1) ---

export interface VersionInfo {
  version_no: number
  content: string
  note: string | null
  created_at: string
}

export const getVersions = (segmentId: number) =>
  request<VersionInfo[]>(`/segments/${segmentId}/versions`)

export const restoreVersion = (segmentId: number, versionNo: number) =>
  request<SegmentView>(`/segments/${segmentId}/restore/${versionNo}`, { method: 'POST' })

// --- Comments (Stage 6.3) ---

export interface CommentInfo {
  id: number
  segment_id: number
  body: string
  resolved: boolean
  created_at: string
}

export const getComments = (segmentId: number) =>
  request<CommentInfo[]>(`/segments/${segmentId}/comments`)

export const addComment = (segmentId: number, body: string) =>
  request<CommentInfo>(`/segments/${segmentId}/comments`, {
    method: 'POST',
    body: JSON.stringify({ body }),
  })

export const updateComment = (
  commentId: number,
  data: { body?: string; resolved?: boolean },
) => request<CommentInfo>(`/comments/${commentId}`, { method: 'PUT', body: JSON.stringify(data) })

export const deleteComment = (commentId: number) =>
  request<void>(`/comments/${commentId}`, { method: 'DELETE' })

export const startRun = (req: StartRunRequest) =>
  request<{ run_id: number }>('/translation/runs', {
    method: 'POST',
    body: JSON.stringify(req),
  })

export const cancelRun = (runId: number) =>
  request<{ cancelled: boolean }>(`/translation/runs/${runId}/cancel`, { method: 'POST' })

export const getActiveRun = (chapterId: number) =>
  request<{ run_id: number | null }>(`/translation/chapters/${chapterId}/active-run`)

// Absolute path from origin — used directly by EventSource (SSE).
export const runEventsUrl = (runId: number) => `/api/translation/runs/${runId}/events`

// --- Model comparison (Stage 4.4) ---

export interface CompareVariant {
  provider_id: number
  model: string
}

export interface VariantResult {
  provider_id: number
  provider_label: string
  model: string
  text: string
  prompt_tokens: number
  completion_tokens: number
  cost: number
  error: string | null
}

export const compareSegment = (segment_id: number, variants: CompareVariant[]) =>
  request<VariantResult[]>('/comparison/segment', {
    method: 'POST',
    body: JSON.stringify({ segment_id, variants }),
  })

// --- Stats & pricing ---

export interface BookStats {
  segments_total: number
  segments_translated: number
  prompt_tokens: number
  completion_tokens: number
  cost: number
  projected_total_cost: number
}

export interface PriceRow {
  model: string
  input_per_m: number
  output_per_m: number
  overridden: boolean
}

export const getStats = () => request<BookStats>('/projects/stats')

// --- Glossary ---

export interface GlossaryEntry {
  id: number
  source: string
  target: string
  keep_original: boolean
  category: string
  note: string | null
}

export const listGlossary = () => request<GlossaryEntry[]>('/glossary')

export const addGlossary = (data: {
  source: string
  target?: string
  keep_original?: boolean
  category?: string
  note?: string | null
}) => request<GlossaryEntry>('/glossary', { method: 'POST', body: JSON.stringify(data) })

export const updateGlossary = (
  id: number,
  data: { target?: string; keep_original?: boolean; note?: string | null },
) => request<GlossaryEntry>(`/glossary/${id}`, { method: 'PUT', body: JSON.stringify(data) })

export const deleteGlossary = (id: number) =>
  request<void>(`/glossary/${id}`, { method: 'DELETE' })

export const exportGlossary = (path: string) =>
  request<{ count: number }>('/glossary/export', { method: 'POST', body: JSON.stringify({ path }) })

export const importGlossary = (path: string) =>
  request<{ added: number; updated: number }>('/glossary/import', {
    method: 'POST',
    body: JSON.stringify({ path }),
  })

// --- Knowledge entities + extraction ---

export interface Entity {
  id: number
  entity_type: string
  name: string
  aliases: string[]
  description: string | null
  proposed_target: string
  frequency: number
  approved: boolean
}

export interface ExtractStatus {
  status: string
  done: number
  total: number
  written: number
  error: string | null
}

export const listEntities = () => request<Entity[]>('/entities')

export const updateEntity = (
  id: number,
  data: { entity_type?: string; proposed_target?: string },
) => request<Entity>(`/entities/${id}`, { method: 'PUT', body: JSON.stringify(data) })

export const approveEntity = (id: number) =>
  request<Entity>(`/entities/${id}/approve`, { method: 'POST' })

export const deleteEntity = (id: number) =>
  request<void>(`/entities/${id}`, { method: 'DELETE' })

export const startExtract = (provider_id: number, model: string, max_candidates = 150) =>
  request<{ job_id: number }>('/entities/extract', {
    method: 'POST',
    body: JSON.stringify({ provider_id, model, max_candidates }),
  })

export const extractEventsUrl = (jobId: number) => `/api/entities/extract/${jobId}/events`

// --- Project translation settings (modes + style) ---

export interface ProjectSettings {
  translation_mode: string
  style_params: Record<string, number>
  default_provider_id: number | null
  default_model: string | null
}

export const getProjectSettings = () => request<ProjectSettings>('/projects/settings')

export const updateProjectSettings = (data: {
  translation_mode?: string
  style_params?: Record<string, number>
  default_provider_id?: number | null
  default_model?: string | null
}) =>
  request<ProjectSettings>('/projects/settings', {
    method: 'PUT',
    body: JSON.stringify(data),
  })

// --- Character cards ---

export interface CharacterCard {
  id: number
  name: string
  aliases: string[]
  gender: string | null
  age: string | null
  speech: string | null
  personality: string | null
  notes: string | null
}

export type CharacterFields = Omit<CharacterCard, 'id'>

export const listCharacters = () => request<CharacterCard[]>('/characters')

export const addCharacter = (data: Partial<CharacterFields> & { name: string }) =>
  request<CharacterCard>('/characters', { method: 'POST', body: JSON.stringify(data) })

export const updateCharacter = (id: number, data: Partial<CharacterFields>) =>
  request<CharacterCard>(`/characters/${id}`, { method: 'PUT', body: JSON.stringify(data) })

export const deleteCharacter = (id: number) =>
  request<void>(`/characters/${id}`, { method: 'DELETE' })

export const seedCharacters = () =>
  request<{ created: number }>('/characters/seed', { method: 'POST' })

// --- Style Analyzer ---

export interface StyleProfile {
  summary: string | null
}

export const getStyleProfile = () => request<StyleProfile>('/style')

export const analyzeStyle = (provider_id: number, model: string) =>
  request<StyleProfile>('/style/analyze', {
    method: 'POST',
    body: JSON.stringify({ provider_id, model }),
  })

// --- QA: consistency check (Stage 4.1) ---

export interface ConsistencyIssue {
  kind: string
  severity: 'error' | 'warning' | 'info'
  chapter_id: number
  chapter_title: string | null
  segment_id: number
  segment_position: number
  message: string
  term: string | null
  source_excerpt: string
  target_excerpt: string
}

export interface ConsistencyReport {
  issues: ConsistencyIssue[]
  segments_checked: number
  counts: Record<string, number>
}

export const runConsistencyCheck = () =>
  request<ConsistencyReport>('/qa/consistency', { method: 'POST' })

// --- QA: AI review (Stage 4.2) ---

export interface AiQaStatus {
  status: string
  done: number
  total: number
  issues_found: number
  report_id: number | null
  error: string | null
}

export interface AiQaIssue {
  segment_id: number
  chapter_id: number
  chapter_title: string | null
  segment_position: number
  severity: 'high' | 'medium' | 'low'
  category: string
  comment: string
  source_excerpt: string
  target_excerpt: string
}

export const startAiReview = (
  provider_id: number,
  model: string,
  scope: 'book' | 'chapter' = 'book',
  target_id: number | null = null,
) =>
  request<{ job_id: number }>('/qa/review', {
    method: 'POST',
    body: JSON.stringify({ provider_id, model, scope, target_id }),
  })

export const cancelAiReview = (jobId: number) =>
  request<{ cancelled: boolean }>(`/qa/review/${jobId}/cancel`, { method: 'POST' })

export const getAiReviewResult = (jobId: number) =>
  request<AiQaIssue[]>(`/qa/review/${jobId}/result`)

export const aiReviewEventsUrl = (jobId: number) => `/api/qa/review/${jobId}/events`

// --- QA: saved reports (Stage 4.3) ---

export interface QaReportSummary {
  id: number
  kind: string
  scope: string
  target_id: number | null
  provider: string | null
  model: string | null
  issues_total: number
  open_count: number
  created_at: string
}

export interface SavedQaIssue {
  id: number
  report_id: number
  severity: 'high' | 'medium' | 'low'
  category: string
  message: string
  segment_id: number | null
  chapter_id: number | null
  segment_position: number | null
  chapter_title: string | null
  source_excerpt: string
  target_excerpt: string
  status: 'open' | 'fixed' | 'ignored'
}

export const listQaReports = () => request<QaReportSummary[]>('/qa/reports')

export const getQaReportIssues = (reportId: number) =>
  request<SavedQaIssue[]>(`/qa/reports/${reportId}/issues`)

export const setQaIssueStatus = (issueId: number, status: 'open' | 'fixed' | 'ignored') =>
  request<SavedQaIssue>(`/qa/reports/issues/${issueId}`, {
    method: 'PUT',
    body: JSON.stringify({ status }),
  })

export const deleteQaReport = (reportId: number) =>
  request<void>(`/qa/reports/${reportId}`, { method: 'DELETE' })

// --- Smart search & replace (Stage 6.4) ---

export interface SearchMatch {
  segment_id: number
  chapter_id: number
  chapter_title: string | null
  segment_position: number
  count: number
  excerpt: string
}

export interface SearchOptions {
  case_sensitive?: boolean
  whole_word?: boolean
  use_morphology?: boolean
}

export const searchCapabilities = () =>
  request<{ morphology: boolean }>('/search/capabilities')

export const searchBook = (query: string, opts: SearchOptions) =>
  request<SearchMatch[]>('/search', { method: 'POST', body: JSON.stringify({ query, ...opts }) })

export const replaceBook = (
  query: string,
  replacement: string,
  opts: { case_sensitive?: boolean; whole_word?: boolean },
) =>
  request<{ segments: number; occurrences: number }>('/search/replace', {
    method: 'POST',
    body: JSON.stringify({ query, replacement, ...opts }),
  })

export const getPrices = () => request<PriceRow[]>('/settings/prices')

export const setPrice = (model: string, input_per_m: number, output_per_m: number) =>
  request<PriceRow[]>('/settings/prices', {
    method: 'PUT',
    body: JSON.stringify({ model, input_per_m, output_per_m }),
  })
