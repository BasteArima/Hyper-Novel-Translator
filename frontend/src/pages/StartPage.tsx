import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAppStore } from '../store/appStore'
import { pickOpenFile, pickSaveFile } from '../api/native'

export function StartPage() {
  const createProject = useAppStore((s) => s.createProject)
  const openProject = useAppStore((s) => s.openProject)
  const setError = useAppStore((s) => s.setError)
  const navigate = useNavigate()

  const [title, setTitle] = useState('')
  const [path, setPath] = useState('')
  const [sourceLang, setSourceLang] = useState('en')
  const [targetLang, setTargetLang] = useState('ru')
  const [busy, setBusy] = useState(false)

  async function browseSave() {
    const p = await pickSaveFile(title ? `${title}.hnt` : 'book.hnt')
    if (p) setPath(p)
  }

  async function handleCreate() {
    if (!title.trim() || !path.trim()) {
      setError('Укажите название и путь к файлу проекта.')
      return
    }
    setBusy(true)
    try {
      await createProject({ path, title, source_lang: sourceLang, target_lang: targetLang })
      navigate('/project')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось создать проект')
    } finally {
      setBusy(false)
    }
  }

  async function handleOpen() {
    const p = await pickOpenFile()
    if (!p) return
    setBusy(true)
    try {
      await openProject(p)
      navigate('/project')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось открыть проект')
    } finally {
      setBusy(false)
    }
  }

  const inputCls =
    'w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-1 text-2xl font-semibold">Новый проект книги</h1>
      <p className="mb-6 text-sm text-zinc-500">
        Каждая книга — отдельный проект с собственной базой знаний и словарём.
      </p>

      <div className="space-y-4 rounded-lg border border-zinc-200 p-5 dark:border-zinc-700">
        <div>
          <label className="mb-1 block text-sm font-medium">Название</label>
          <input
            className={inputCls}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Название книги"
          />
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium">Файл проекта (.hnt)</label>
          <div className="flex gap-2">
            <input
              className={inputCls}
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder="C:\\...\\book.hnt"
            />
            <button
              onClick={() => void browseSave()}
              className="shrink-0 rounded-md border border-zinc-300 px-3 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            >
              Обзор…
            </button>
          </div>
        </div>

        <div className="flex gap-4">
          <div className="flex-1">
            <label className="mb-1 block text-sm font-medium">Исходный язык</label>
            <input
              className={inputCls}
              value={sourceLang}
              onChange={(e) => setSourceLang(e.target.value)}
              placeholder="en"
            />
          </div>
          <div className="flex-1">
            <label className="mb-1 block text-sm font-medium">Целевой язык</label>
            <input
              className={inputCls}
              value={targetLang}
              onChange={(e) => setTargetLang(e.target.value)}
              placeholder="ru"
            />
          </div>
        </div>

        <div className="flex items-center gap-3 pt-2">
          <button
            onClick={() => void handleCreate()}
            disabled={busy}
            className="rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
          >
            Создать проект
          </button>
          <span className="text-sm text-zinc-400">или</span>
          <button
            onClick={() => void handleOpen()}
            disabled={busy}
            className="rounded-md border border-zinc-300 px-4 py-2 text-sm font-medium hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Открыть существующий…
          </button>
        </div>
      </div>
    </div>
  )
}
