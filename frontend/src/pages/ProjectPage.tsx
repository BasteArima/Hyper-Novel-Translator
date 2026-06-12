import { useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useAppStore } from '../store/appStore'
import * as api from '../api/client'
import { pickImportFile } from '../api/native'

export function ProjectPage() {
  const current = useAppStore((s) => s.current)
  const navigate = useNavigate()

  const [outline, setOutline] = useState<api.ChapterOutline[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function reloadOutline() {
    try {
      setOutline(await api.getOutline())
    } catch {
      setOutline([])
    }
  }

  useEffect(() => {
    if (!current) {
      navigate('/')
      return
    }
    api
      .getOutline()
      .then((o) => setOutline(o))
      .catch(() => setOutline([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current])

  async function handleImport() {
    const path = await pickImportFile()
    if (!path) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const res = await api.importDocument(path)
      setNotice(`Импортировано: ${res.chapters} глав, ${res.segments} сегментов.`)
      await reloadOutline()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось импортировать документ')
    } finally {
      setBusy(false)
    }
  }

  if (!current) return null

  const totalSegments = outline.reduce((sum, c) => sum + c.segment_count, 0)

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{current.title}</h1>
          <div className="text-sm text-zinc-500">
            {current.source_lang} → {current.target_lang}
          </div>
        </div>
        <button
          onClick={() => void handleImport()}
          disabled={busy}
          className="shrink-0 rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {busy ? 'Импорт…' : '+ Импортировать книгу'}
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-4 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {outline.length === 0 ? (
        <div className="rounded-lg border border-dashed border-zinc-300 p-8 text-center text-zinc-400 dark:border-zinc-700">
          Книга ещё не загружена.
          <div className="mt-2 text-xs">
            Нажмите «Импортировать книгу» и выберите файл TXT, Markdown или DOCX.
          </div>
        </div>
      ) : (
        <>
          <div className="mb-2 text-sm text-zinc-500">
            {outline.length} глав · {totalSegments} сегментов
          </div>
          <ol className="divide-y divide-zinc-200 overflow-hidden rounded-lg border border-zinc-200 dark:divide-zinc-700 dark:border-zinc-700">
            {outline.map((ch) => (
              <li
                key={ch.id}
                className="flex items-center justify-between px-4 py-2.5 text-sm hover:bg-zinc-50 dark:hover:bg-zinc-800/50"
              >
                <span className="truncate">
                  <span className="mr-2 text-zinc-400">{ch.position + 1}.</span>
                  {ch.title ?? <span className="text-zinc-400">Без названия</span>}
                </span>
                <span className="shrink-0 text-xs text-zinc-400">{ch.segment_count} сегм.</span>
              </li>
            ))}
          </ol>
          <div className="mt-4 rounded-lg border border-dashed border-zinc-300 p-4 text-center text-xs text-zinc-400 dark:border-zinc-700">
            Редактор перевода (оригинал ↔ перевод) появится в задаче 1.6
          </div>
        </>
      )}
    </div>
  )
}
