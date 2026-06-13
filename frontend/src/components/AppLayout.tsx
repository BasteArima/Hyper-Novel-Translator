import { useEffect } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'
import { useAppStore } from '../store/appStore'
import { Sidebar } from './Sidebar'
import { Toaster } from './Toaster'

export function AppLayout() {
  const init = useAppStore((s) => s.init)
  const theme = useAppStore((s) => s.theme)
  const toggleTheme = useAppStore((s) => s.toggleTheme)
  const health = useAppStore((s) => s.health)
  const error = useAppStore((s) => s.error)
  const navigate = useNavigate()

  useEffect(() => {
    void init()
  }, [init])

  return (
    <div className="flex h-full flex-col bg-white text-zinc-900 dark:bg-zinc-900 dark:text-zinc-100">
      <header className="flex items-center justify-between border-b border-zinc-200 px-4 py-2 dark:border-zinc-700">
        <div className="flex items-baseline gap-2">
          <span className="text-lg font-semibold">HyperNovelTranslator</span>
          <span className="text-xs text-zinc-400">
            {health ? `v${health.version}` : 'нет связи с ядром'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/settings')}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            title="Настройки провайдеров"
          >
            ⚙️ Провайдеры
          </button>
          <button
            onClick={toggleTheme}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
            title="Переключить тему"
          >
            {theme === 'dark' ? '☀️ Светлая' : '🌙 Тёмная'}
          </button>
        </div>
      </header>

      {error && (
        <div className="border-b border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="flex min-h-0 flex-1">
        <Sidebar />
        <main className="min-w-0 flex-1 overflow-auto p-6">
          <Outlet />
        </main>
      </div>

      <Toaster />
    </div>
  )
}
