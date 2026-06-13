import { useEffect, useState } from 'react'
import * as api from '../api/client'
import { diffWords } from '../lib/diff'

function DiffView({ from, to }: { from: string; to: string }) {
  const parts = diffWords(from, to)
  return (
    <div className="whitespace-pre-wrap text-sm leading-relaxed">
      {parts.map((p, i) =>
        p.type === 'eq' ? (
          <span key={i}>{p.text}</span>
        ) : p.type === 'del' ? (
          <span
            key={i}
            className="bg-red-100 text-red-700 line-through dark:bg-red-900/40 dark:text-red-300"
          >
            {p.text}
          </span>
        ) : (
          <span
            key={i}
            className="bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300"
          >
            {p.text}
          </span>
        ),
      )}
    </div>
  )
}

export function VersionsModal({
  segment,
  onClose,
  onRestored,
}: {
  segment: api.SegmentView
  onClose: () => void
  onRestored: (s: api.SegmentView) => void
}) {
  const [versions, setVersions] = useState<api.VersionInfo[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [diffOf, setDiffOf] = useState<number | null>(null)

  useEffect(() => {
    api
      .getVersions(segment.id)
      .then(setVersions)
      .catch(() => setVersions([]))
  }, [segment.id])

  async function restore(versionNo: number) {
    setError(null)
    try {
      onRestored(await api.restoreVersion(segment.id, versionNo))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось восстановить')
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="my-8 w-full max-w-2xl rounded-xl border border-zinc-200 bg-white p-5 shadow-xl dark:border-zinc-700 dark:bg-zinc-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-lg font-semibold">История перевода</h3>
          <button
            onClick={onClose}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Закрыть
          </button>
        </div>

        <div className="mb-3 rounded-lg border border-zinc-200 bg-zinc-50 p-2 text-sm dark:border-zinc-700 dark:bg-zinc-800/50">
          <div className="mb-1 text-xs text-zinc-400">Текущий перевод</div>
          {segment.translation || <span className="text-zinc-400">—</span>}
        </div>

        {error && (
          <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        )}

        {versions === null ? (
          <div className="text-sm text-zinc-400">Загрузка…</div>
        ) : versions.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-400 dark:border-zinc-700">
            Прошлых версий пока нет. Они появляются при правках и повторном переводе.
          </div>
        ) : (
          <ul className="space-y-2">
            {versions.map((v) => (
              <li
                key={v.version_no}
                className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
              >
                <div className="mb-1 flex items-center justify-between text-xs text-zinc-400">
                  <span>
                    Версия {v.version_no} · {v.created_at.slice(0, 16).replace('T', ' ')}
                  </span>
                  <div className="flex gap-1.5">
                    <button
                      onClick={() => setDiffOf(diffOf === v.version_no ? null : v.version_no)}
                      className="rounded border border-zinc-300 px-2 py-0.5 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
                    >
                      {diffOf === v.version_no ? 'Текст' : 'Сравнить'}
                    </button>
                    <button
                      onClick={() => void restore(v.version_no)}
                      className="rounded border border-violet-300 px-2 py-0.5 text-violet-700 hover:bg-violet-50 dark:border-violet-800 dark:text-violet-300 dark:hover:bg-violet-950"
                    >
                      Восстановить
                    </button>
                  </div>
                </div>
                {diffOf === v.version_no ? (
                  <DiffView from={v.content} to={segment.translation ?? ''} />
                ) : (
                  <div className="whitespace-pre-wrap text-sm">{v.content}</div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
