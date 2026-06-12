import { useEffect, useRef, useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS } from '../api/client'

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

const TERMINAL = ['completed', 'failed', 'cancelled']

const SEVERITY_META: Record<string, { label: string; cls: string }> = {
  error: { label: 'Ошибка', cls: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300' },
  high: { label: 'Важно', cls: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300' },
  warning: {
    label: 'Предупреждение',
    cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  },
  medium: {
    label: 'Средне',
    cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  },
  info: { label: 'Заметка', cls: 'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300' },
  low: { label: 'Мелочь', cls: 'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300' },
}

const KIND_LABELS: Record<string, string> = {
  untranslated: 'Нет перевода',
  glossary_keep: 'Словарь: «не переводить»',
  glossary_missing: 'Словарь: перевод не применён',
  repeated_diverges: 'Повтор переведён иначе',
  number_mismatch: 'Числа не совпадают',
}

type Tab = 'offline' | 'ai'

type IssueStatus = 'open' | 'fixed' | 'ignored'

function IssueCard({
  severity,
  tag,
  message,
  chapterLabel,
  source,
  target,
  onOpen,
  status,
  onSetStatus,
}: {
  severity: string
  tag: string
  message: string
  chapterLabel: string
  source: string
  target: string
  onOpen: () => void
  status?: IssueStatus
  onSetStatus?: (status: IssueStatus) => void
}) {
  const sev = SEVERITY_META[severity] ?? SEVERITY_META.info
  const dimmed = status === 'fixed' || status === 'ignored'
  return (
    <li
      className={`rounded-lg border border-zinc-200 p-3 dark:border-zinc-700 ${
        dimmed ? 'opacity-60' : ''
      }`}
    >
      <div className="mb-1 flex flex-wrap items-center gap-2">
        <span className={`rounded px-2 py-0.5 text-xs ${sev.cls}`}>{sev.label}</span>
        <span className="text-xs font-medium text-zinc-500">{tag}</span>
        {status === 'fixed' && <span className="text-xs text-emerald-600">✓ исправлено</span>}
        {status === 'ignored' && <span className="text-xs text-zinc-400">пропущено</span>}
        <button
          onClick={onOpen}
          className="ml-auto text-xs text-violet-600 hover:underline dark:text-violet-400"
        >
          {chapterLabel} ›
        </button>
      </div>
      <div className="text-sm">{message}</div>
      <div className="mt-1 space-y-0.5 text-xs text-zinc-500">
        <div className="truncate">
          <span className="text-zinc-400">ориг:</span> {source}
        </div>
        {target && (
          <div className="truncate">
            <span className="text-zinc-400">пер.:</span> {target}
          </div>
        )}
      </div>
      {onSetStatus && (
        <div className="mt-2 flex gap-1.5 text-xs">
          {status !== 'fixed' && (
            <button
              onClick={() => onSetStatus('fixed')}
              className="rounded border border-emerald-300 px-2 py-0.5 text-emerald-700 hover:bg-emerald-50 dark:border-emerald-800 dark:text-emerald-300 dark:hover:bg-emerald-950"
            >
              Исправлено
            </button>
          )}
          {status !== 'ignored' && (
            <button
              onClick={() => onSetStatus('ignored')}
              className="rounded border border-zinc-300 px-2 py-0.5 text-zinc-500 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Пропустить
            </button>
          )}
          {status !== 'open' && (
            <button
              onClick={() => onSetStatus('open')}
              className="rounded border border-zinc-300 px-2 py-0.5 text-zinc-500 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Вернуть
            </button>
          )}
        </div>
      )}
    </li>
  )
}

function OfflineCheck({ onOpenChapter }: { onOpenChapter: (id: number) => void }) {
  const [report, setReport] = useState<api.ConsistencyReport | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<string>('all')

  async function run() {
    setRunning(true)
    setError(null)
    try {
      setReport(await api.runConsistencyCheck())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось выполнить проверку')
    } finally {
      setRunning(false)
    }
  }

  const issues = report?.issues.filter((i) => filter === 'all' || i.severity === filter) ?? []

  return (
    <>
      <div className="mb-3 flex items-center gap-3">
        <p className="text-sm text-zinc-500">
          Быстрая проверка без модели: пустые переводы, словарь, числа, повторы.
        </p>
        <button
          onClick={() => void run()}
          disabled={running}
          className="ml-auto shrink-0 rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {running ? 'Проверяю…' : report ? 'Проверить снова' : 'Запустить проверку'}
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {report && (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <span className="text-zinc-500">Проверено сегментов: {report.segments_checked}.</span>
            {(['all', 'error', 'warning', 'info'] as const).map((key) => {
              const count = key === 'all' ? report.issues.length : (report.counts[key] ?? 0)
              const label = key === 'all' ? 'Все' : SEVERITY_META[key].label
              return (
                <button
                  key={key}
                  onClick={() => setFilter(key)}
                  className={`rounded-md border px-2.5 py-1 ${
                    filter === key
                      ? 'border-violet-500 bg-violet-50 text-violet-700 dark:bg-violet-950/40 dark:text-violet-300'
                      : 'border-zinc-300 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800'
                  }`}
                >
                  {label} ({count})
                </button>
              )
            })}
          </div>

          {report.issues.length === 0 ? (
            <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-6 text-center text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              Проблем не найдено. ✓
            </div>
          ) : (
            <ul className="space-y-2">
              {issues.map((i, idx) => (
                <IssueCard
                  key={idx}
                  severity={i.severity}
                  tag={KIND_LABELS[i.kind] ?? i.kind}
                  message={i.message}
                  chapterLabel={`${i.chapter_title ?? `Глава ${i.chapter_id}`} · сегм. #${i.segment_position}`}
                  source={i.source_excerpt}
                  target={i.target_excerpt}
                  onOpen={() => onOpenChapter(i.chapter_id)}
                />
              ))}
            </ul>
          )}
        </>
      )}
    </>
  )
}

function AiReview({ onOpenChapter }: { onOpenChapter: (id: number) => void }) {
  const [providers, setProviders] = useState<api.ProviderInfo[]>([])
  const [providerId, setProviderId] = useState<number | null>(null)
  const [model, setModel] = useState('')
  const [job, setJob] = useState<api.AiQaStatus | null>(null)
  const [reports, setReports] = useState<api.QaReportSummary[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [issues, setIssues] = useState<api.SavedQaIssue[]>([])
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<string>('all')
  const esRef = useRef<EventSource | null>(null)
  const jobRef = useRef<number | null>(null)

  function refreshReports() {
    return api.listQaReports().then(setReports).catch(() => {})
  }

  useEffect(() => {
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
    void refreshReports()
    return () => {
      esRef.current?.close()
    }
  }, [])

  async function openReport(reportId: number) {
    setSelected(reportId)
    setFilter('all')
    try {
      setIssues(await api.getQaReportIssues(reportId))
    } catch {
      setIssues([])
    }
  }

  async function run() {
    if (providerId == null) {
      setError('Сначала добавьте провайдера в Настройках.')
      return
    }
    setError(null)
    setRunning(true)
    setJob(null)
    try {
      const { job_id } = await api.startAiReview(providerId, model, 'book', null)
      jobRef.current = job_id
      const es = new EventSource(api.aiReviewEventsUrl(job_id))
      esRef.current = es
      es.onmessage = (e) => {
        const update: api.AiQaStatus = JSON.parse(e.data)
        setJob(update)
        if (TERMINAL.includes(update.status)) {
          es.close()
          esRef.current = null
          setRunning(false)
          if (update.status === 'failed') {
            setError(update.error ?? 'Проверка не удалась')
          } else {
            void refreshReports()
            if (update.report_id != null) void openReport(update.report_id)
          }
        }
      }
      es.onerror = () => {
        es.close()
        esRef.current = null
        setRunning(false)
      }
    } catch (e) {
      setRunning(false)
      setError(e instanceof Error ? e.message : 'Не удалось запустить AI-проверку')
    }
  }

  function cancel() {
    if (jobRef.current != null) void api.cancelAiReview(jobRef.current)
  }

  async function setStatus(issueId: number, status: IssueStatus) {
    try {
      const updated = await api.setQaIssueStatus(issueId, status)
      setIssues((cur) => cur.map((i) => (i.id === issueId ? updated : i)))
      void refreshReports()
    } catch {
      /* ignore */
    }
  }

  async function removeReport(reportId: number) {
    await api.deleteQaReport(reportId).catch(() => {})
    if (selected === reportId) {
      setSelected(null)
      setIssues([])
    }
    void refreshReports()
  }

  const shown = issues.filter((i) => filter === 'all' || i.severity === filter)

  return (
    <>
      <p className="mb-2 text-sm text-zinc-500">
        Глубокая проверка перевода моделью: потерянный смысл, местоимения, согласование
        времён, терминология. Расходует токены провайдера. Отчёты сохраняются.
      </p>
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
        {running ? (
          <button
            onClick={cancel}
            className="rounded-md border border-red-300 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
          >
            Отменить
          </button>
        ) : (
          <button
            onClick={() => void run()}
            className="rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700"
          >
            Проверить книгу
          </button>
        )}
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {running && job && (
        <div className="mb-3 text-sm text-zinc-500">
          Проверено {job.done}/{job.total} · найдено {job.issues_found}
        </div>
      )}

      {reports.length > 0 && (
        <div className="mb-4">
          <div className="mb-1 text-xs font-medium text-zinc-400">Сохранённые отчёты</div>
          <ul className="space-y-1">
            {reports.map((r) => (
              <li
                key={r.id}
                className={`flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm ${
                  selected === r.id
                    ? 'border-violet-500 bg-violet-50 dark:bg-violet-950/40'
                    : 'border-zinc-200 dark:border-zinc-700'
                }`}
              >
                <button onClick={() => void openReport(r.id)} className="flex-1 text-left">
                  <span className="font-medium">{r.created_at.slice(0, 16).replace('T', ' ')}</span>
                  <span className="ml-2 text-xs text-zinc-500">
                    {r.model ?? r.provider ?? 'AI'} · проблем: {r.issues_total} · открыто:{' '}
                    {r.open_count}
                  </span>
                </button>
                <button
                  onClick={() => void removeReport(r.id)}
                  className="text-xs text-red-600 hover:underline dark:text-red-400"
                >
                  Удалить
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {selected != null && (
        <>
          {issues.length > 0 && (
            <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
              {(['all', 'high', 'medium', 'low'] as const).map((key) => {
                const count =
                  key === 'all' ? issues.length : issues.filter((i) => i.severity === key).length
                const label = key === 'all' ? 'Все' : SEVERITY_META[key].label
                return (
                  <button
                    key={key}
                    onClick={() => setFilter(key)}
                    className={`rounded-md border px-2.5 py-1 ${
                      filter === key
                        ? 'border-violet-500 bg-violet-50 text-violet-700 dark:bg-violet-950/40 dark:text-violet-300'
                        : 'border-zinc-300 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800'
                    }`}
                  >
                    {label} ({count})
                  </button>
                )
              })}
            </div>
          )}
          {issues.length === 0 ? (
            <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-6 text-center text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              В этом отчёте проблем нет. ✓
            </div>
          ) : (
            <ul className="space-y-2">
              {shown.map((i) => (
                <IssueCard
                  key={i.id}
                  severity={i.severity}
                  tag={i.category}
                  message={i.message}
                  chapterLabel={`${i.chapter_title ?? `Глава ${i.chapter_id}`} · сегм. #${i.segment_position}`}
                  source={i.source_excerpt}
                  target={i.target_excerpt}
                  onOpen={() => i.chapter_id != null && onOpenChapter(i.chapter_id)}
                  status={i.status}
                  onSetStatus={(s) => void setStatus(i.id, s)}
                />
              ))}
            </ul>
          )}
        </>
      )}
    </>
  )
}

export function QaPanel({
  onBack,
  onOpenChapter,
}: {
  onBack: () => void
  onOpenChapter: (chapterId: number) => void
}) {
  const [tab, setTab] = useState<Tab>('offline')

  return (
    <div>
      <div className="mb-3 flex items-center gap-3">
        <button
          onClick={onBack}
          className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          ← Назад
        </button>
        <h2 className="text-lg font-semibold">Проверка качества</h2>
      </div>

      <div className="mb-4 flex gap-2">
        {(
          [
            ['offline', 'Быстрая'],
            ['ai', 'AI-проверка'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`rounded-md border px-3 py-1.5 text-sm ${
              tab === key
                ? 'border-violet-500 bg-violet-50 text-violet-700 dark:bg-violet-950/40 dark:text-violet-300'
                : 'border-zinc-300 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'offline' ? (
        <OfflineCheck onOpenChapter={onOpenChapter} />
      ) : (
        <AiReview onOpenChapter={onOpenChapter} />
      )}
    </div>
  )
}
