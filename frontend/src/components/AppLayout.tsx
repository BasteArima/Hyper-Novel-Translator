import { useEffect, useState } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'
import * as api from '../api/client'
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
  const [update, setUpdate] = useState<api.UpdateInfo | null>(null)

  useEffect(() => {
    void init()
    // Best-effort update check; failures are silent.
    api
      .checkUpdate()
      .then((u) => {
        if (u.update_available) setUpdate(u)
      })
      .catch(() => {})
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

      {update && (
        <div className="flex items-center gap-3 border-b border-violet-300 bg-violet-50 px-4 py-2 text-sm text-violet-800 dark:border-violet-800 dark:bg-violet-950 dark:text-violet-200">
          <span>
            Доступна новая версия {update.latest} (у вас {update.current}).
          </span>
          {update.url && (
            <a
              href={update.url}
              target="_blank"
              rel="noreferrer"
              className="font-medium underline hover:no-underline"
            >
              Скачать
            </a>
          )}
          <button
            onClick={() => setUpdate(null)}
            className="ml-auto text-xs opacity-70 hover:opacity-100"
          >
            Позже
          </button>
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
