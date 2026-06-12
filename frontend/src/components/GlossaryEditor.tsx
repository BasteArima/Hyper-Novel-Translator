import { useEffect, useState } from 'react'
import * as api from '../api/client'
import { pickExportFile, pickImportFile } from '../api/native'

const CATEGORIES = ['term', 'character', 'place', 'org', 'item', 'magic', 'event', 'world']

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

function GlossaryRow({
  entry,
  onChanged,
  onDeleted,
}: {
  entry: api.GlossaryEntry
  onChanged: (e: api.GlossaryEntry) => void
  onDeleted: (id: number) => void
}) {
  const [target, setTarget] = useState(entry.target)

  async function saveTarget() {
    if (target === entry.target) return
    onChanged(await api.updateGlossary(entry.id, { target }))
  }

  async function toggleKeep() {
    onChanged(await api.updateGlossary(entry.id, { keep_original: !entry.keep_original }))
  }

  return (
    <div className="flex items-center gap-2 border-b border-zinc-100 py-1.5 text-sm dark:border-zinc-800">
      <span className="w-40 shrink-0 truncate font-mono text-xs" title={entry.source}>
        {entry.source}
      </span>
      <input
        className={`${inputCls} flex-1`}
        value={target}
        onChange={(e) => setTarget(e.target.value)}
        onBlur={() => void saveTarget()}
        disabled={entry.keep_original}
        placeholder={entry.keep_original ? '(оставить оригинал)' : 'перевод'}
      />
      <label className="flex shrink-0 items-center gap-1 text-xs text-zinc-500">
        <input type="checkbox" checked={entry.keep_original} onChange={() => void toggleKeep()} />
        не переводить
      </label>
      <span className="w-20 shrink-0 text-xs text-zinc-400">{entry.category}</span>
      <button
        onClick={() => void onDeleted(entry.id)}
        className="shrink-0 rounded border border-red-300 px-2 py-0.5 text-xs text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
      >
        ✕
      </button>
    </div>
  )
}

export function GlossaryEditor({ onBack }: { onBack: () => void }) {
  const [entries, setEntries] = useState<api.GlossaryEntry[]>([])
  const [source, setSource] = useState('')
  const [target, setTarget] = useState('')
  const [category, setCategory] = useState('term')
  const [keepOriginal, setKeepOriginal] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function reload() {
    setEntries(await api.listGlossary())
  }

  useEffect(() => {
    api.listGlossary().then(setEntries).catch(() => setEntries([]))
  }, [])

  async function add() {
    if (!source.trim()) return
    setError(null)
    try {
      await api.addGlossary({ source, target, keep_original: keepOriginal, category })
      setSource('')
      setTarget('')
      setKeepOriginal(false)
      await reload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось добавить термин')
    }
  }

  async function doExport() {
    const path = await pickExportFile('glossary.csv')
    if (!path) return
    const res = await api.exportGlossary(path)
    setNotice(`Экспортировано ${res.count} терминов → ${path}`)
  }

  async function doImport() {
    const path = await pickImportFile()
    if (!path) return
    try {
      const res = await api.importGlossary(path)
      setNotice(`Импорт: добавлено ${res.added}, обновлено ${res.updated}`)
      await reload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось импортировать словарь')
    }
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            ← Назад
          </button>
          <h2 className="text-lg font-semibold">Словарь ({entries.length})</h2>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => void doImport()}
            className="rounded-md border border-zinc-300 px-3 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Импорт (CSV/JSON)
          </button>
          <button
            onClick={() => void doExport()}
            className="rounded-md border border-zinc-300 px-3 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Экспорт
          </button>
        </div>
      </div>

      {notice && (
        <div className="mb-3 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {notice}
        </div>
      )}
      {error && (
        <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-zinc-200 p-2 dark:border-zinc-700">
        <input
          className={`${inputCls} w-40`}
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="оригинал"
        />
        <input
          className={`${inputCls} flex-1`}
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder="перевод"
          disabled={keepOriginal}
        />
        <select className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-1 text-xs text-zinc-500">
          <input
            type="checkbox"
            checked={keepOriginal}
            onChange={(e) => setKeepOriginal(e.target.checked)}
          />
          не переводить
        </label>
        <button
          onClick={() => void add()}
          className="rounded-md bg-violet-600 px-3 py-1 text-sm font-medium text-white hover:bg-violet-700"
        >
          Добавить
        </button>
      </div>

      <div className="rounded-lg border border-zinc-200 px-3 py-1 dark:border-zinc-700">
        {entries.length === 0 && (
          <div className="py-6 text-center text-sm text-zinc-400">Словарь пуст</div>
        )}
        {entries.map((entry) => (
          <GlossaryRow
            key={`${entry.id}:${entry.target}:${entry.keep_original}`}
            entry={entry}
            onChanged={(updated) =>
              setEntries((prev) => prev.map((e) => (e.id === updated.id ? updated : e)))
            }
            onDeleted={async (id) => {
              await api.deleteGlossary(id)
              setEntries((prev) => prev.filter((e) => e.id !== id))
            }}
          />
        ))}
      </div>
    </div>
  )
}
