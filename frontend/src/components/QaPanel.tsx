import { useState } from 'react'
import * as api from '../api/client'

const SEVERITY_META: Record<string, { label: string; cls: string }> = {
  error: { label: 'Ошибка', cls: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300' },
  warning: {
    label: 'Предупреждение',
    cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  },
  info: { label: 'Заметка', cls: 'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300' },
}

const KIND_LABELS: Record<string, string> = {
  untranslated: 'Нет перевода',
  glossary_keep: 'Словарь: «не переводить»',
  glossary_missing: 'Словарь: перевод не применён',
  repeated_diverges: 'Повтор переведён иначе',
  number_mismatch: 'Числа не совпадают',
}

export function QaPanel({
  onBack,
  onOpenChapter,
}: {
  onBack: () => void
  onOpenChapter: (chapterId: number) => void
}) {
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

  const issues =
    report?.issues.filter((i) => filter === 'all' || i.severity === filter) ?? []

  return (
    <div>
      <div className="mb-3 flex items-center gap-3">
        <button
          onClick={onBack}
          className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          ← Назад
        </button>
        <h2 className="text-lg font-semibold">Проверка консистентности</h2>
        <button
          onClick={() => void run()}
          disabled={running}
          className="ml-auto rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {running ? 'Проверяю…' : report ? 'Проверить снова' : 'Запустить проверку'}
        </button>
      </div>

      <p className="mb-3 text-sm text-zinc-500">
        Быстрая проверка без обращения к модели: пустые переводы, соблюдение словаря,
        сохранение чисел и одинаковый перевод повторяющихся фрагментов.
      </p>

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
              const count =
                key === 'all'
                  ? report.issues.length
                  : (report.counts[key] ?? 0)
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
              {issues.map((i, idx) => {
                const sev = SEVERITY_META[i.severity] ?? SEVERITY_META.info
                return (
                  <li
                    key={idx}
                    className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
                  >
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      <span className={`rounded px-2 py-0.5 text-xs ${sev.cls}`}>{sev.label}</span>
                      <span className="text-xs font-medium text-zinc-500">
                        {KIND_LABELS[i.kind] ?? i.kind}
                      </span>
                      <button
                        onClick={() => onOpenChapter(i.chapter_id)}
                        className="ml-auto text-xs text-violet-600 hover:underline dark:text-violet-400"
                      >
                        {i.chapter_title ?? `Глава ${i.chapter_id}`} · сегм. #{i.segment_position} ›
                      </button>
                    </div>
                    <div className="text-sm">{i.message}</div>
                    <div className="mt-1 space-y-0.5 text-xs text-zinc-500">
                      <div className="truncate">
                        <span className="text-zinc-400">ориг:</span> {i.source_excerpt}
                      </div>
                      {i.target_excerpt && (
                        <div className="truncate">
                          <span className="text-zinc-400">пер.:</span> {i.target_excerpt}
                        </div>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </>
      )}
    </div>
  )
}
