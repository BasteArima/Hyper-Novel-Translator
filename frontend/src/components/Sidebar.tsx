import { useNavigate } from 'react-router-dom'
import { useAppStore } from '../store/appStore'

export function Sidebar() {
  const current = useAppStore((s) => s.current)
  const recent = useAppStore((s) => s.recent)
  const openProject = useAppStore((s) => s.openProject)
  const closeProject = useAppStore((s) => s.closeProject)
  const setError = useAppStore((s) => s.setError)
  const navigate = useNavigate()

  async function open(path: string) {
    try {
      await openProject(path)
      navigate('/project')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка открытия проекта')
    }
  }

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-zinc-200 dark:border-zinc-700">
      <div className="p-3">
        <button
          onClick={() => navigate('/')}
          className="w-full rounded-md bg-violet-600 px-3 py-2 text-sm font-medium text-white hover:bg-violet-700"
        >
          + Новый / Открыть
        </button>
      </div>

      {current && (
        <div className="mx-3 mb-2 rounded-md border border-violet-300 bg-violet-50 p-2 text-sm dark:border-violet-800 dark:bg-violet-950/40">
          <div className="font-medium">{current.title}</div>
          <div className="text-xs text-zinc-500">
            {current.source_lang} → {current.target_lang}
          </div>
          <button
            onClick={() => void closeProject()}
            className="mt-1 text-xs text-zinc-500 underline hover:text-zinc-700 dark:hover:text-zinc-300"
          >
            Закрыть проект
          </button>
        </div>
      )}

      <div className="px-3 py-1 text-xs font-semibold uppercase tracking-wide text-zinc-400">
        Недавние
      </div>
      <nav className="min-h-0 flex-1 overflow-auto px-2 pb-3">
        {recent.length === 0 && (
          <div className="px-2 py-1 text-sm text-zinc-400">Пока пусто</div>
        )}
        {recent.map((r) => (
          <button
            key={r.path}
            onClick={() => void open(r.path)}
            className="block w-full truncate rounded px-2 py-1.5 text-left text-sm hover:bg-zinc-100 dark:hover:bg-zinc-800"
            title={r.path}
          >
            {r.title ?? r.path}
          </button>
        ))}
      </nav>
    </aside>
  )
}
