import { useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS } from '../api/client'

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

type Row = { providerId: number | null; model: string }

export function CompareModal({
  segment,
  providers,
  onApply,
  onClose,
}: {
  segment: api.SegmentView
  providers: api.ProviderInfo[]
  onApply: (text: string) => void
  onClose: () => void
}) {
  const first = providers[0]
  const second = providers[1] ?? providers[0]
  const [rows, setRows] = useState<Row[]>([
    { providerId: first?.id ?? null, model: first?.default_model ?? 'claude-opus-4-8' },
    { providerId: second?.id ?? null, model: second?.default_model ?? 'gpt-4o' },
  ])
  const [results, setResults] = useState<api.VariantResult[] | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function setRow(i: number, patch: Partial<Row>) {
    setRows((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)))
  }

  async function compare() {
    const variants = rows
      .filter((r) => r.providerId != null && r.model.trim())
      .map((r) => ({ provider_id: r.providerId as number, model: r.model.trim() }))
    if (variants.length === 0) {
      setError('Укажите хотя бы один вариант (провайдер + модель).')
      return
    }
    setError(null)
    setRunning(true)
    setResults(null)
    try {
      setResults(await api.compareSegment(segment.id, variants))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось сравнить')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="my-8 w-full max-w-5xl rounded-xl border border-zinc-200 bg-white p-5 shadow-xl dark:border-zinc-700 dark:bg-zinc-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-lg font-semibold">Сравнение моделей</h3>
          <button
            onClick={onClose}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Закрыть
          </button>
        </div>

        <div className="mb-3 rounded-lg border border-zinc-200 bg-zinc-50 p-2 text-sm dark:border-zinc-700 dark:bg-zinc-800/50">
          <span className="text-xs text-zinc-400">Оригинал: </span>
          {segment.source_text}
        </div>

        <div className="mb-3 space-y-2">
          {rows.map((r, i) => (
            <div key={i} className="flex flex-wrap items-center gap-2">
              <select
                className={inputCls}
                value={r.providerId ?? ''}
                onChange={(e) => {
                  const id = Number(e.target.value)
                  const p = providers.find((x) => x.id === id)
                  setRow(i, { providerId: id, model: p?.default_model ?? r.model })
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
                value={r.model}
                onChange={(e) => setRow(i, { model: e.target.value })}
                placeholder="модель"
              />
              {rows.length > 1 && (
                <button
                  onClick={() => setRows((rs) => rs.filter((_, idx) => idx !== i))}
                  className="text-xs text-red-600 hover:underline dark:text-red-400"
                >
                  убрать
                </button>
              )}
            </div>
          ))}
          <button
            onClick={() => setRows((rs) => [...rs, { providerId: first?.id ?? null, model: '' }])}
            className="text-xs text-violet-600 hover:underline dark:text-violet-400"
          >
            + добавить вариант
          </button>
        </div>

        <button
          onClick={() => void compare()}
          disabled={running}
          className="mb-4 rounded-md bg-violet-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {running ? 'Перевожу…' : 'Сравнить'}
        </button>

        {error && (
          <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        )}

        {results && (
          <div className="grid gap-3 md:grid-cols-2">
            {results.map((r, i) => (
              <div
                key={i}
                className="flex flex-col rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
              >
                <div className="mb-1 flex items-center justify-between text-xs text-zinc-500">
                  <span className="font-medium">{r.model}</span>
                  <span>${r.cost.toFixed(5)}</span>
                </div>
                {r.error ? (
                  <div className="text-sm text-red-600 dark:text-red-400">Ошибка: {r.error}</div>
                ) : (
                  <>
                    <div className="mb-2 flex-1 whitespace-pre-wrap text-sm">{r.text}</div>
                    <button
                      onClick={() => onApply(r.text)}
                      className="self-start rounded-md border border-emerald-300 px-3 py-1 text-xs text-emerald-700 hover:bg-emerald-50 dark:border-emerald-800 dark:text-emerald-300 dark:hover:bg-emerald-950"
                    >
                      Выбрать этот вариант
                    </button>
                  </>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
