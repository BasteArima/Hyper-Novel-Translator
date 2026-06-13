import { useEffect, useState } from 'react'
import * as api from '../api/client'
import { toast } from '../store/toastStore'

function prettyName(name: string): string {
  // "<stem>-YYYYMMDD-HHMMSS-µs.hnt" → "YYYY-MM-DD HH:MM:SS"
  const m = name.match(/(\d{8})-(\d{6})/)
  if (!m) return name
  const d = m[1]
  const t = m[2]
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)} ${t.slice(0, 2)}:${t.slice(2, 4)}:${t.slice(4, 6)}`
}

export function BackupsModal({
  onClose,
  onRestored,
}: {
  onClose: () => void
  onRestored: (info: api.ProjectInfo) => void
}) {
  const [backups, setBackups] = useState<api.BackupEntry[] | null>(null)
  const [busy, setBusy] = useState(false)

  function reload() {
    api.listBackups().then(setBackups).catch(() => setBackups([]))
  }

  useEffect(() => {
    reload()
  }, [])

  async function create() {
    setBusy(true)
    try {
      await api.createBackup()
      toast.success('Резервная копия создана.')
      reload()
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Не удалось создать копию')
    } finally {
      setBusy(false)
    }
  }

  async function restore(path: string) {
    if (!window.confirm('Восстановить проект из этой копии? Текущее состояние будет заменено.'))
      return
    setBusy(true)
    try {
      const info = await api.restoreBackup(path)
      toast.success('Проект восстановлен из копии.')
      onRestored(info)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Не удалось восстановить')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="my-8 w-full max-w-xl rounded-xl border border-zinc-200 bg-white p-5 shadow-xl dark:border-zinc-700 dark:bg-zinc-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-lg font-semibold">Резервные копии</h3>
          <button
            onClick={onClose}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Закрыть
          </button>
        </div>

        <p className="mb-3 text-xs text-zinc-500">
          Копии хранятся рядом с файлом проекта (папка <code>.backups</code>). Сам проект —
          это один файл <code>.hnt</code>: его можно копировать, переносить и хранить в
          синхронизируемой папке (Dropbox/Drive/OneDrive).
        </p>

        <button
          onClick={() => void create()}
          disabled={busy}
          className="mb-4 rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          Создать копию сейчас
        </button>

        {backups === null ? (
          <div className="text-sm text-zinc-400">Загрузка…</div>
        ) : backups.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-400 dark:border-zinc-700">
            Копий пока нет.
          </div>
        ) : (
          <ul className="space-y-2">
            {backups.map((b) => (
              <li
                key={b.path}
                className="flex items-center justify-between rounded-lg border border-zinc-200 px-3 py-2 text-sm dark:border-zinc-700"
              >
                <span>{prettyName(b.name)}</span>
                <button
                  onClick={() => void restore(b.path)}
                  disabled={busy}
                  className="rounded border border-violet-300 px-2 py-0.5 text-xs text-violet-700 hover:bg-violet-50 disabled:opacity-50 dark:border-violet-800 dark:text-violet-300 dark:hover:bg-violet-950"
                >
                  Восстановить
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
