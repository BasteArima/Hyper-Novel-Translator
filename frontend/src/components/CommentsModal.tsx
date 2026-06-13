import { useEffect, useState } from 'react'
import * as api from '../api/client'

export function CommentsModal({
  segment,
  onClose,
  onChanged,
}: {
  segment: api.SegmentView
  onClose: () => void
  onChanged: () => void
}) {
  const [comments, setComments] = useState<api.CommentInfo[]>([])
  const [draft, setDraft] = useState('')
  const [error, setError] = useState<string | null>(null)

  async function reload() {
    try {
      setComments(await api.getComments(segment.id))
    } catch {
      setComments([])
    }
  }

  useEffect(() => {
    api
      .getComments(segment.id)
      .then(setComments)
      .catch(() => setComments([]))
  }, [segment.id])

  async function add() {
    if (!draft.trim()) return
    setError(null)
    try {
      await api.addComment(segment.id, draft.trim())
      setDraft('')
      await reload()
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось добавить комментарий')
    }
  }

  async function toggle(c: api.CommentInfo) {
    await api.updateComment(c.id, { resolved: !c.resolved }).catch(() => {})
    await reload()
  }

  async function remove(id: number) {
    await api.deleteComment(id).catch(() => {})
    await reload()
    onChanged()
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
          <h3 className="text-lg font-semibold">Комментарии</h3>
          <button
            onClick={onClose}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Закрыть
          </button>
        </div>

        <div className="mb-3 rounded-lg border border-zinc-200 bg-zinc-50 p-2 text-xs text-zinc-500 dark:border-zinc-700 dark:bg-zinc-800/50">
          {segment.source_text}
        </div>

        {error && (
          <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        )}

        <ul className="mb-3 space-y-2">
          {comments.length === 0 && (
            <li className="text-sm text-zinc-400">Пока нет комментариев.</li>
          )}
          {comments.map((c) => (
            <li
              key={c.id}
              className={`rounded-lg border border-zinc-200 p-2 dark:border-zinc-700 ${
                c.resolved ? 'opacity-60' : ''
              }`}
            >
              <div className={`text-sm ${c.resolved ? 'line-through' : ''}`}>{c.body}</div>
              <div className="mt-1 flex items-center gap-2 text-xs text-zinc-400">
                <span>{c.created_at.slice(0, 16).replace('T', ' ')}</span>
                <button onClick={() => void toggle(c)} className="ml-auto hover:text-violet-600">
                  {c.resolved ? 'Вернуть' : 'Решено'}
                </button>
                <button
                  onClick={() => void remove(c.id)}
                  className="text-red-600 hover:underline dark:text-red-400"
                >
                  Удалить
                </button>
              </div>
            </li>
          ))}
        </ul>

        <div className="flex gap-2">
          <textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            rows={2}
            placeholder="Новый комментарий…"
            className="flex-1 resize-y rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-700 dark:bg-zinc-800"
          />
          <button
            onClick={() => void add()}
            className="self-end rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700"
          >
            Добавить
          </button>
        </div>
      </div>
    </div>
  )
}
