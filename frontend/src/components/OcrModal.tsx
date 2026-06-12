import { useEffect, useRef, useState } from 'react'
import * as api from '../api/client'
import { pickImportFile } from '../api/native'

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

const TERMINAL = ['completed', 'failed', 'cancelled']

const ENGINE_LABELS: Record<string, string> = {
  rapidocr: 'RapidOCR (встроенный)',
  tesseract: 'Tesseract',
  cloud: 'Облачный',
}

export function OcrModal({
  initialPath,
  onClose,
  onDone,
}: {
  initialPath?: string | null
  onClose: () => void
  onDone: (chapters: number, segments: number) => void
}) {
  const [engines, setEngines] = useState<api.OcrEngineInfo[]>([])
  const [engine, setEngine] = useState<string>('')
  const [path, setPath] = useState<string | null>(initialPath ?? null)
  const [job, setJob] = useState<api.OcrStatus | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const esRef = useRef<EventSource | null>(null)
  const jobRef = useRef<number | null>(null)

  useEffect(() => {
    api
      .listOcrEngines()
      .then((es) => {
        setEngines(es)
        const first = es.find((e) => e.available)
        if (first) setEngine(first.name)
      })
      .catch(() => {})
    return () => {
      esRef.current?.close()
    }
  }, [])

  async function choose() {
    const p = await pickImportFile()
    if (p) setPath(p)
  }

  async function run() {
    if (!path) {
      setError('Сначала выберите PDF или изображение скана.')
      return
    }
    setError(null)
    setRunning(true)
    setJob(null)
    try {
      const { job_id } = await api.startOcrImport(path, engine || null)
      jobRef.current = job_id
      const es = new EventSource(api.ocrEventsUrl(job_id))
      esRef.current = es
      es.onmessage = (e) => {
        const update: api.OcrStatus = JSON.parse(e.data)
        setJob(update)
        if (TERMINAL.includes(update.status)) {
          es.close()
          esRef.current = null
          setRunning(false)
          if (update.status === 'completed') onDone(update.chapters, update.segments)
          if (update.status === 'failed') setError(update.error ?? 'Распознавание не удалось')
        }
      }
      es.onerror = () => {
        es.close()
        esRef.current = null
        setRunning(false)
      }
    } catch (e) {
      setRunning(false)
      setError(e instanceof Error ? e.message : 'Не удалось запустить OCR')
    }
  }

  function cancel() {
    if (jobRef.current != null) void api.cancelOcrImport(jobRef.current)
  }

  const noEngine = engines.length > 0 && engines.every((e) => !e.available)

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
          <h3 className="text-lg font-semibold">Распознавание текста (OCR)</h3>
          <button
            onClick={onClose}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Закрыть
          </button>
        </div>

        <p className="mb-3 text-sm text-zinc-500">
          Для сканов PDF и изображений без текстового слоя. Текст распознаётся локально и
          добавляется в проект как главы.
        </p>

        {noEngine && (
          <div className="mb-3 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300">
            Нет доступного движка OCR. Установите зависимости (extra «ocr») или Tesseract.
          </div>
        )}

        <div className="mb-3 flex flex-wrap items-center gap-2">
          <button
            onClick={() => void choose()}
            className="rounded-md border border-zinc-300 px-3 py-1.5 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Выбрать файл
          </button>
          <span className="max-w-xs truncate text-xs text-zinc-500">{path ?? 'файл не выбран'}</span>
        </div>

        <div className="mb-4 flex flex-wrap items-center gap-2">
          <label className="text-sm text-zinc-500">Движок:</label>
          <select className={inputCls} value={engine} onChange={(e) => setEngine(e.target.value)}>
            {engines.map((e) => (
              <option key={e.name} value={e.name} disabled={!e.available}>
                {ENGINE_LABELS[e.name] ?? e.name}
                {e.available ? '' : ' — недоступен'}
              </option>
            ))}
          </select>
          {running ? (
            <button
              onClick={cancel}
              className="rounded-md border border-red-300 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
            >
              Отменить
            </button>
          ) : (
            <button
              onClick={() => void run()}
              disabled={noEngine}
              className="rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
            >
              Распознать
            </button>
          )}
        </div>

        {error && (
          <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        )}

        {job && (
          <>
            <div className="mb-1 text-sm text-zinc-500">
              {job.status === 'running' || job.status === 'queued'
                ? `Распознаю страницы: ${job.done}/${job.total}`
                : job.status === 'completed'
                  ? `Готово: ${job.chapters} глав, ${job.segments} сегментов.`
                  : job.status}
            </div>
            {job.total > 0 && (
              <div className="h-1.5 w-full overflow-hidden rounded bg-zinc-200 dark:bg-zinc-800">
                <div
                  className="h-full bg-violet-500 transition-all"
                  style={{ width: `${(job.done / job.total) * 100}%` }}
                />
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
