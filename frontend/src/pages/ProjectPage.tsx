import { useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useAppStore } from '../store/appStore'
import * as api from '../api/client'
import { pickExportFile, pickImportFile, pickImportFiles } from '../api/native'
import { ChapterEditor } from '../components/ChapterEditor'
import { GlossaryEditor } from '../components/GlossaryEditor'
import { EntitiesPanel } from '../components/EntitiesPanel'
import { TranslationSettings } from '../components/TranslationSettings'
import { CharactersPanel } from '../components/CharactersPanel'
import { QaPanel } from '../components/QaPanel'
import { OcrModal } from '../components/OcrModal'
import { SearchPanel } from '../components/SearchPanel'
import { BackupsModal } from '../components/BackupsModal'
import { toast } from '../store/toastStore'

export function ProjectPage() {
  const current = useAppStore((s) => s.current)
  const navigate = useNavigate()

  const [outline, setOutline] = useState<api.ChapterOutline[]>([])
  const [stats, setStats] = useState<api.BookStats | null>(null)
  const [selected, setSelected] = useState<api.ChapterOutline | null>(null)
  const [showGlossary, setShowGlossary] = useState(false)
  const [showEntities, setShowEntities] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [showCharacters, setShowCharacters] = useState(false)
  const [showQa, setShowQa] = useState(false)
  const [showSearch, setShowSearch] = useState(false)
  const [ocr, setOcr] = useState<{ path?: string | null } | null>(null)
  const [showBackups, setShowBackups] = useState(false)
  const [busy, setBusy] = useState(false)

  async function reloadOutline() {
    try {
      setOutline(await api.getOutline())
    } catch {
      setOutline([])
    }
    api.getStats().then(setStats).catch(() => setStats(null))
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
    api.getStats().then(setStats).catch(() => setStats(null))
    // Warn once if the project file is locked by another machine (synced folder).
    api
      .getSyncStatus()
      .then((s) => {
        if (s.foreign_lock) {
          toast.error(
            `Похоже, проект открыт на другом устройстве (${s.foreign_lock.host}). ` +
              'Изменения могут конфликтовать — синхронизируйте папку и переоткройте проект.',
          )
        }
      })
      .catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current])

  async function handleExport() {
    const safeTitle = (current?.title ?? 'translation').replace(/[\\/:*?"<>|]/g, '_')
    const path = await pickExportFile(`${safeTitle}.docx`)
    if (!path) return
    try {
      const res = await api.exportDocument(path)
      toast.success(`Экспортировано: ${res.path}`)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Не удалось экспортировать')
    }
  }

  async function handleImport() {
    const path = await pickImportFile()
    if (!path) return
    setBusy(true)
    try {
      const res = await api.importDocument(path)
      toast.success(`Импортировано: ${res.chapters} глав, ${res.segments} сегментов.`)
      await reloadOutline()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Не удалось импортировать документ'
      toast.error(msg)
      // A scanned PDF has no text layer — offer OCR on the same file.
      if (/OCR|скан/i.test(msg)) setOcr({ path })
    } finally {
      setBusy(false)
    }
  }

  async function handleOverlay() {
    const src = await pickImportFile()
    if (!src) return
    if (!src.toLowerCase().endsWith('.pdf')) {
      toast.error('Для оверлея выберите исходный PDF.')
      return
    }
    const out = await pickExportFile('overlay.pdf')
    if (!out) return
    const shrink = window.confirm(
      'Если перевод не влезает в рамку: OK — ужать шрифт под рамку; Отмена — оставить шрифт и разрешить выход за рамку.',
    )
    try {
      const r = await api.exportOverlay(src, out, shrink ? 'shrink' : 'spill')
      let msg = `PDF-оверлей готов: страниц ${r.pages}, заменено блоков ${r.blocks_translated}.`
      if (r.overflow_blocks) msg += ` Переполнено: ${r.overflow_blocks}.`
      if (r.untranslated_left) msg += ` Не хватило переводов: ${r.untranslated_left} (порядок блоков не совпал?).`
      toast.success(msg)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Не удалось создать оверлей')
    }
  }

  async function handleBatchImport() {
    const paths = await pickImportFiles()
    if (paths.length === 0) return
    setBusy(true)
    try {
      const results = await api.importBatch(paths)
      const ok = results.filter((r) => r.ok)
      const failed = results.filter((r) => !r.ok)
      const chapters = ok.reduce((s, r) => s + r.chapters, 0)
      let msg = `Импортировано файлов: ${ok.length}, глав: ${chapters}.`
      if (failed.length) msg += ` Не удалось: ${failed.length} (${failed.map((f) => f.path.split(/[\\/]/).pop()).join(', ')}).`
      toast.success(msg)
      await reloadOutline()
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Не удалось выполнить пакетный импорт')
    } finally {
      setBusy(false)
    }
  }

  if (!current) return null

  if (showGlossary) {
    return (
      <div className="mx-auto max-w-4xl">
        <GlossaryEditor onBack={() => setShowGlossary(false)} />
      </div>
    )
  }

  if (showEntities) {
    return (
      <div className="mx-auto max-w-4xl">
        <EntitiesPanel onBack={() => setShowEntities(false)} />
      </div>
    )
  }

  if (showSettings) {
    return (
      <div className="mx-auto max-w-2xl">
        <TranslationSettings onBack={() => setShowSettings(false)} />
      </div>
    )
  }

  if (showCharacters) {
    return (
      <div className="mx-auto max-w-4xl">
        <CharactersPanel onBack={() => setShowCharacters(false)} />
      </div>
    )
  }

  if (showQa) {
    return (
      <div className="mx-auto max-w-4xl">
        <QaPanel
          onBack={() => setShowQa(false)}
          onOpenChapter={(chapterId) => {
            const ch = outline.find((c) => c.id === chapterId)
            if (ch) {
              setShowQa(false)
              setSelected(ch)
            }
          }}
        />
      </div>
    )
  }

  if (showSearch) {
    return (
      <div className="mx-auto max-w-4xl">
        <SearchPanel
          onBack={() => setShowSearch(false)}
          onOpenChapter={(chapterId) => {
            const ch = outline.find((c) => c.id === chapterId)
            if (ch) {
              setShowSearch(false)
              setSelected(ch)
            }
          }}
        />
      </div>
    )
  }

  if (selected) {
    return (
      <div className="mx-auto max-w-5xl">
        <ChapterEditor
          chapter={selected}
          onBack={() => {
            setSelected(null)
            void reloadOutline()
          }}
        />
      </div>
    )
  }

  const totalSegments = outline.reduce((sum, c) => sum + c.segment_count, 0)

  return (
    <div className="mx-auto max-w-5xl">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{current.title}</h1>
          <div className="text-sm text-zinc-500">
            {current.source_lang} → {current.target_lang}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2">
          <button
            onClick={() => setShowSettings(true)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Стиль
          </button>
          <button
            onClick={() => setShowCharacters(true)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Персонажи
          </button>
          <button
            onClick={() => setShowEntities(true)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Сущности
          </button>
          <button
            onClick={() => setShowGlossary(true)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Словарь
          </button>
          {outline.length > 0 && (
            <button
              onClick={() => setShowSearch(true)}
              className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Поиск
            </button>
          )}
          {outline.length > 0 && (
            <button
              onClick={() => setShowQa(true)}
              className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Проверка
            </button>
          )}
          {outline.length > 0 && (
            <button
              onClick={() => void handleExport()}
              className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Экспорт
            </button>
          )}
          {outline.length > 0 && (
            <button
              onClick={() => void handleOverlay()}
              title="Наложить перевод на исходный PDF, сохранив вёрстку и картинки"
              className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              PDF-оверлей
            </button>
          )}
          <button
            onClick={() => setShowBackups(true)}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Копии
          </button>
          <button
            onClick={() => void handleBatchImport()}
            disabled={busy}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Пакетно
          </button>
          <button
            onClick={() => setOcr({})}
            className="rounded-md border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            OCR
          </button>
          <button
            onClick={() => void handleImport()}
            disabled={busy}
            className="rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
          >
            {busy ? 'Импорт…' : '+ Импортировать книгу'}
          </button>
        </div>
      </div>

      {showBackups && (
        <BackupsModal
          onClose={() => setShowBackups(false)}
          onRestored={(info) => {
            setShowBackups(false)
            useAppStore.setState({ current: info })
            void reloadOutline()
          }}
        />
      )}

      {ocr && (
        <OcrModal
          initialPath={ocr.path}
          onClose={() => setOcr(null)}
          onDone={(chapters, segments) => {
            setOcr(null)
            toast.success(`Распознано: ${chapters} глав, ${segments} сегментов.`)
            void reloadOutline()
          }}
        />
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
          {stats && (
            <div className="mb-3 grid grid-cols-2 gap-2 rounded-lg border border-zinc-200 p-3 text-sm sm:grid-cols-4 dark:border-zinc-700">
              <div>
                <div className="text-xs text-zinc-400">Переведено</div>
                <div className="font-medium">
                  {stats.segments_translated}/{stats.segments_total}
                </div>
              </div>
              <div>
                <div className="text-xs text-zinc-400">Токены (in/out)</div>
                <div className="font-medium">
                  {stats.prompt_tokens.toLocaleString()} / {stats.completion_tokens.toLocaleString()}
                </div>
              </div>
              <div>
                <div className="text-xs text-zinc-400">Стоимость</div>
                <div className="font-medium">${stats.cost.toFixed(4)}</div>
              </div>
              <div>
                <div className="text-xs text-zinc-400">Прогноз книги</div>
                <div className="font-medium">${stats.projected_total_cost.toFixed(4)}</div>
              </div>
            </div>
          )}
          <div className="mb-2 text-sm text-zinc-500">
            {outline.length} глав · {totalSegments} сегментов
          </div>
          <ol className="divide-y divide-zinc-200 overflow-hidden rounded-lg border border-zinc-200 dark:divide-zinc-700 dark:border-zinc-700">
            {outline.map((ch) => (
              <li key={ch.id}>
                <button
                  onClick={() => setSelected(ch)}
                  className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm hover:bg-zinc-50 dark:hover:bg-zinc-800/50"
                >
                  <span className="truncate">
                    <span className="mr-2 text-zinc-400">{ch.position + 1}.</span>
                    {ch.title ?? <span className="text-zinc-400">Без названия</span>}
                  </span>
                  <span className="shrink-0 text-xs text-zinc-400">
                    {ch.segment_count} сегм. ›
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  )
}
