import { useEffect, useState } from 'react'
import * as api from '../api/client'

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1.5 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

export function SearchPanel({
  onBack,
  onOpenChapter,
}: {
  onBack: () => void
  onOpenChapter: (chapterId: number) => void
}) {
  const [query, setQuery] = useState('')
  const [replacement, setReplacement] = useState('')
  const [caseSensitive, setCaseSensitive] = useState(false)
  const [wholeWord, setWholeWord] = useState(false)
  const [morphology, setMorphology] = useState(false)
  const [morphAvailable, setMorphAvailable] = useState(false)
  const [matches, setMatches] = useState<api.SearchMatch[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .searchCapabilities()
      .then((c) => setMorphAvailable(c.morphology))
      .catch(() => setMorphAvailable(false))
  }, [])

  async function find() {
    if (!query.trim()) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      setMatches(
        await api.searchBook(query, {
          case_sensitive: caseSensitive,
          whole_word: wholeWord,
          use_morphology: morphology && morphAvailable,
        }),
      )
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка поиска')
    } finally {
      setBusy(false)
    }
  }

  async function replace() {
    if (!query.trim()) return
    const total = (matches ?? []).reduce((s, m) => s + m.count, 0)
    if (!window.confirm(`Заменить все вхождения «${query}» на «${replacement}»? Найдено: ${total}.`))
      return
    setBusy(true)
    setError(null)
    try {
      const r = await api.replaceBook(query, replacement, {
        case_sensitive: caseSensitive,
        whole_word: wholeWord,
      })
      setNotice(`Заменено вхождений: ${r.occurrences} в ${r.segments} сегментах.`)
      await find()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка замены')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <div className="mb-3 flex items-center gap-3">
        <button
          onClick={onBack}
          className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          ← Назад
        </button>
        <h2 className="text-lg font-semibold">Поиск и замена</h2>
      </div>

      <div className="mb-3 space-y-2 rounded-lg border border-zinc-200 p-3 dark:border-zinc-700">
        <div className="flex flex-wrap gap-2">
          <input
            className={`${inputCls} flex-1`}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && void find()}
            placeholder="Найти…"
          />
          <input
            className={`${inputCls} flex-1`}
            value={replacement}
            onChange={(e) => setReplacement(e.target.value)}
            placeholder="Заменить на…"
          />
        </div>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={caseSensitive}
              onChange={(e) => setCaseSensitive(e.target.checked)}
            />
            Учитывать регистр
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={wholeWord}
              onChange={(e) => setWholeWord(e.target.checked)}
            />
            Слово целиком
          </label>
          <label
            className={`flex items-center gap-1.5 ${morphAvailable ? '' : 'text-zinc-400'}`}
            title={
              morphAvailable
                ? 'Находить все словоформы (падежи, числа) — только поиск'
                : 'pymorphy3 недоступен'
            }
          >
            <input
              type="checkbox"
              checked={morphology}
              disabled={!morphAvailable}
              onChange={(e) => setMorphology(e.target.checked)}
            />
            Все словоформы (RU)
          </label>
          <div className="ml-auto flex gap-2">
            <button
              onClick={() => void find()}
              disabled={busy}
              className="rounded-md border border-zinc-300 px-3 py-1.5 text-sm font-medium hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Найти
            </button>
            <button
              onClick={() => void replace()}
              disabled={busy || !query.trim()}
              className="rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
            >
              Заменить все
            </button>
          </div>
        </div>
        <p className="text-xs text-zinc-400">
          Поиск и замена идут по тексту перевода. Замена сохраняется как новая версия
          (можно откатить). «Все словоформы» влияет только на поиск.
        </p>
      </div>

      {error && (
        <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-3 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {matches && (
        <>
          <div className="mb-2 text-sm text-zinc-500">
            Найдено сегментов: {matches.length}, вхождений:{' '}
            {matches.reduce((s, m) => s + m.count, 0)}.
          </div>
          <ul className="space-y-2">
            {matches.map((m) => (
              <li
                key={m.segment_id}
                className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
              >
                <div className="mb-1 flex items-center justify-between text-xs text-zinc-400">
                  <span>
                    {m.chapter_title ?? `Глава ${m.chapter_id}`} · сегм. #{m.segment_position} ·
                    вхождений: {m.count}
                  </span>
                  <button
                    onClick={() => onOpenChapter(m.chapter_id)}
                    className="text-violet-600 hover:underline dark:text-violet-400"
                  >
                    Открыть ›
                  </button>
                </div>
                <div className="text-sm">{m.excerpt}</div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
