import { type CSSProperties, type ReactNode, memo, useCallback, useEffect, useRef, useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS } from '../api/client'
import { CompareModal } from './CompareModal'
import { VersionsModal } from './VersionsModal'
import { CommentsModal } from './CommentsModal'

const TERMINAL = ['completed', 'cancelled', 'failed']

// Wrap occurrences of glossary terms in the source text with a highlight.
function highlightTerms(text: string, terms: string[]): ReactNode {
  if (terms.length === 0) return text
  const escaped = [...terms]
    .sort((a, b) => b.length - a.length)
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const re = new RegExp(`(${escaped.join('|')})`, 'gi')
  const lower = new Set(terms.map((t) => t.toLowerCase()))
  return text.split(re).map((part, i) =>
    lower.has(part.toLowerCase()) ? (
      <mark
        key={i}
        className="rounded bg-amber-200 px-0.5 dark:bg-amber-500/30 dark:text-amber-100"
      >
        {part}
      </mark>
    ) : (
      part
    ),
  )
}

const STATUS_STYLE: Record<string, string> = {
  untranslated: 'bg-zinc-100 text-zinc-500 dark:bg-zinc-800',
  translating: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  translated: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  edited: 'bg-violet-100 text-violet-700 dark:bg-violet-900/40 dark:text-violet-300',
  approved: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
}

const STATUS_LABEL: Record<string, string> = {
  untranslated: 'не переведён',
  translating: 'перевод…',
  translated: 'переведён',
  edited: 'отредактирован',
  approved: 'утверждён',
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`rounded px-1.5 py-0.5 text-[10px] ${STATUS_STYLE[status] ?? ''}`}>
      {STATUS_LABEL[status] ?? status}
    </span>
  )
}

// Skip layout/paint for off-screen rows (state stays in the DOM) — keeps the editor
// responsive on books with thousands of segments. WebView2/Chromium supports it.
const ROW_CV: CSSProperties = {
  contentVisibility: 'auto',
  containIntrinsicSize: 'auto 96px',
} as CSSProperties

const SegmentRow = memo(function SegmentRow({
  segment,
  onSaved,
  onRetranslate,
  onCompare,
  onHistory,
  onComments,
  busy,
  terms,
}: {
  segment: api.SegmentView
  onSaved: (s: api.SegmentView) => void
  onRetranslate: (segmentId: number) => void
  onCompare: (segment: api.SegmentView) => void
  onHistory: (segment: api.SegmentView) => void
  onComments: (segment: api.SegmentView) => void
  busy: boolean
  terms: string[]
}) {
  // Initialized from the prop; the parent remounts this row (via key) when the
  // translation changes server-side, so no prop→state sync effect is needed.
  const [draft, setDraft] = useState(segment.translation ?? '')
  const [saved, setSaved] = useState(false)

  async function save() {
    if (draft === (segment.translation ?? '')) return
    try {
      const updated = await api.saveTranslation(segment.id, draft)
      setSaved(true)
      window.setTimeout(() => setSaved(false), 1200)
      onSaved(updated)
    } catch {
      // keep draft; surfaced elsewhere
    }
  }

  return (
    <div
      style={ROW_CV}
      className="grid grid-cols-2 gap-3 border-b border-zinc-200 px-3 py-2 dark:border-zinc-800"
    >
      <div className="whitespace-pre-wrap text-sm text-zinc-700 dark:text-zinc-300">
        {highlightTerms(segment.source_text, terms)}
      </div>
      <div>
        <div className="mb-1 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <StatusBadge status={segment.status} />
            {saved && <span className="text-[10px] text-emerald-600">сохранено ✓</span>}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => onComments(segment)}
              title="Комментарии к сегменту"
              className="text-xs text-zinc-400 hover:text-violet-600"
            >
              💬{segment.comment_count > 0 ? ` ${segment.comment_count}` : ''}
            </button>
            <button
              onClick={() => onHistory(segment)}
              title="История версий перевода"
              className="text-xs text-zinc-400 hover:text-violet-600"
            >
              🕘
            </button>
            <button
              onClick={() => onCompare(segment)}
              title="Сравнить перевод этого сегмента на разных моделях"
              className="text-xs text-zinc-400 hover:text-violet-600"
            >
              ⚖
            </button>
            <button
              onClick={() => onRetranslate(segment.id)}
              disabled={busy}
              title="Перевести этот сегмент заново"
              className="text-xs text-zinc-400 hover:text-violet-600 disabled:opacity-40"
            >
              ↻
            </button>
          </div>
        </div>
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={() => void save()}
          rows={Math.max(2, Math.ceil(segment.source_text.length / 60))}
          placeholder="—"
          className="w-full resize-y rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-700 dark:bg-zinc-800"
        />
      </div>
    </div>
  )
})

export function ChapterEditor({
  chapter,
  onBack,
}: {
  chapter: api.ChapterOutline
  onBack: () => void
}) {
  const [segments, setSegments] = useState<api.SegmentView[]>([])
  const [terms, setTerms] = useState<string[]>([])
  const [providers, setProviders] = useState<api.ProviderInfo[]>([])
  const [providerId, setProviderId] = useState<number | null>(null)
  const [model, setModel] = useState('')
  const [fallbackProviderId, setFallbackProviderId] = useState<number | null>(null)
  const [fallbackModel, setFallbackModel] = useState('')
  const [run, setRun] = useState<api.RunStatus | null>(null)
  const [running, setRunning] = useState(false)
  const [runId, setRunId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [compareSeg, setCompareSeg] = useState<api.SegmentView | null>(null)
  const [historySeg, setHistorySeg] = useState<api.SegmentView | null>(null)
  const [commentsSeg, setCommentsSeg] = useState<api.SegmentView | null>(null)
  const esRef = useRef<EventSource | null>(null)

  async function reload() {
    setSegments(await api.getChapterSegments(chapter.id))
  }

  useEffect(() => {
    api
      .getChapterSegments(chapter.id)
      .then(setSegments)
      .catch(() => setSegments([]))
    api
      .listGlossary()
      .then((g) => setTerms(g.map((e) => e.source)))
      .catch(() => setTerms([]))
    api
      .listProviders()
      .then((ps) => {
        setProviders(ps)
        const first = ps[0]
        if (first) {
          setProviderId(first.id)
          setModel(first.default_model ?? 'claude-opus-4-8')
        }
      })
      .catch(() => {})
    // Reattach to a translation run already in progress for this chapter.
    api
      .getActiveRun(chapter.id)
      .then(({ run_id }) => {
        if (run_id != null) {
          setRunId(run_id)
          setRunning(true)
          startStream(run_id)
        }
      })
      .catch(() => {})
    return () => {
      esRef.current?.close()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chapter.id])

  function startStream(runIdValue: number) {
    const es = new EventSource(api.runEventsUrl(runIdValue))
    esRef.current = es
    es.onmessage = (e) => {
      const update: api.RunStatus = JSON.parse(e.data)
      setRun(update)
      if (TERMINAL.includes(update.status)) {
        es.close()
        esRef.current = null
        setRunning(false)
        setRunId(null)
        void reload()
      }
    }
    es.onerror = () => {
      es.close()
      esRef.current = null
      setRunning(false)
    }
  }

  async function translate(scope: 'chapter' | 'segment', targetId: number) {
    if (providerId == null) {
      setError('Сначала добавьте провайдера в Настройках.')
      return
    }
    setError(null)
    setRunning(true)
    setRun(null)
    try {
      const { run_id } = await api.startRun({
        scope,
        target_id: targetId,
        provider_id: providerId,
        model,
        fallback_provider_id: fallbackProviderId,
        fallback_model: fallbackProviderId != null ? fallbackModel || model : null,
      })
      setRunId(run_id)
      startStream(run_id)
    } catch (e) {
      setRunning(false)
      setError(e instanceof Error ? e.message : 'Не удалось запустить перевод')
    }
  }

  async function cancel() {
    if (runId != null) await api.cancelRun(runId)
  }

  // Stable callbacks (via a ref to the latest translate) so memoized SegmentRows
  // don't re-render on every SSE progress tick during a run.
  const translateRef = useRef(translate)
  translateRef.current = translate
  const handleSaved = useCallback((updated: api.SegmentView) => {
    setSegments((prev) => prev.map((s) => (s.id === updated.id ? updated : s)))
  }, [])
  const handleRetranslate = useCallback((segmentId: number) => {
    void translateRef.current('segment', segmentId)
  }, [])
  const handleCompare = useCallback((s: api.SegmentView) => setCompareSeg(s), [])
  const handleHistory = useCallback((s: api.SegmentView) => setHistorySeg(s), [])
  const handleComments = useCallback((s: api.SegmentView) => setCommentsSeg(s), [])

  const inputCls =
    'rounded-md border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

  return (
    <div>
      <div className="mb-3 flex items-center gap-3">
        <button
          onClick={onBack}
          className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          ← Главы
        </button>
        <h2 className="text-lg font-semibold">
          {chapter.position + 1}. {chapter.title ?? 'Без названия'}
        </h2>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-zinc-200 p-2 dark:border-zinc-700">
        <select
          className={inputCls}
          value={providerId ?? ''}
          onChange={(e) => {
            const id = Number(e.target.value)
            setProviderId(id)
            const p = providers.find((x) => x.id === id)
            if (p?.default_model) setModel(p.default_model)
          }}
        >
          {providers.length === 0 && <option value="">нет провайдеров</option>}
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} · {PROVIDER_LABELS[p.provider_type]}
            </option>
          ))}
        </select>
        <input
          className={`${inputCls} w-48`}
          value={model}
          onChange={(e) => setModel(e.target.value)}
          placeholder="модель"
        />
        <select
          className={inputCls}
          title="Резервный провайдер (используется автоматически при сбое основного)"
          value={fallbackProviderId ?? ''}
          onChange={(e) => {
            const v = e.target.value
            if (!v) {
              setFallbackProviderId(null)
              return
            }
            const id = Number(v)
            setFallbackProviderId(id)
            const p = providers.find((x) => x.id === id)
            setFallbackModel(p?.default_model ?? model)
          }}
        >
          <option value="">резерв: нет</option>
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              ⛑ {p.name}
            </option>
          ))}
        </select>
        {fallbackProviderId != null && (
          <input
            className={`${inputCls} w-40`}
            value={fallbackModel}
            onChange={(e) => setFallbackModel(e.target.value)}
            placeholder="модель резерва"
          />
        )}
        {running ? (
          <button
            onClick={() => void cancel()}
            className="rounded-md border border-red-300 px-3 py-1 text-sm text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
          >
            Отменить
          </button>
        ) : (
          <button
            onClick={() => void translate('chapter', chapter.id)}
            className="rounded-md bg-violet-600 px-3 py-1 text-sm font-medium text-white hover:bg-violet-700"
          >
            Перевести главу
          </button>
        )}
        {run && (
          <span className="text-xs text-zinc-500">
            {run.segments_done}/{run.segments_total} · ${run.cost.toFixed(4)} ·{' '}
            {run.status}
            {run.error ? ` — ${run.error}` : ''}
          </span>
        )}
      </div>

      {error && (
        <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {run && run.segments_total > 0 && (
        <div className="mb-3 h-1.5 w-full overflow-hidden rounded bg-zinc-200 dark:bg-zinc-800">
          <div
            className="h-full bg-violet-500 transition-all"
            style={{ width: `${(run.segments_done / run.segments_total) * 100}%` }}
          />
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-zinc-200 dark:border-zinc-700">
        <div className="grid grid-cols-2 gap-3 border-b border-zinc-300 bg-zinc-50 px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-zinc-400 dark:border-zinc-700 dark:bg-zinc-800/50">
          <div>Оригинал</div>
          <div>Перевод</div>
        </div>
        {segments.map((seg) => (
          <SegmentRow
            key={`${seg.id}:${seg.translation ?? ''}:${seg.status}`}
            segment={seg}
            busy={running}
            terms={terms}
            onSaved={handleSaved}
            onRetranslate={handleRetranslate}
            onCompare={handleCompare}
            onHistory={handleHistory}
            onComments={handleComments}
          />
        ))}
      </div>

      {compareSeg && (
        <CompareModal
          segment={compareSeg}
          providers={providers}
          onClose={() => setCompareSeg(null)}
          onApply={async (text) => {
            try {
              const updated = await api.saveTranslation(compareSeg.id, text)
              setSegments((prev) => prev.map((s) => (s.id === updated.id ? updated : s)))
            } catch {
              /* surfaced elsewhere */
            }
            setCompareSeg(null)
          }}
        />
      )}

      {historySeg && (
        <VersionsModal
          segment={historySeg}
          onClose={() => setHistorySeg(null)}
          onRestored={(updated) => {
            setSegments((prev) => prev.map((s) => (s.id === updated.id ? updated : s)))
            setHistorySeg(null)
          }}
        />
      )}

      {commentsSeg && (
        <CommentsModal
          segment={commentsSeg}
          onClose={() => setCommentsSeg(null)}
          onChanged={() => void reload()}
        />
      )}
    </div>
  )
}
