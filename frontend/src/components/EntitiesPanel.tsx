import { useEffect, useRef, useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS } from '../api/client'

const TYPES = ['character', 'place', 'org', 'term', 'item', 'magic', 'event', 'world']
const TERMINAL = ['completed', 'cancelled', 'failed']

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

function EntityRow({
  entity,
  onChanged,
  onDeleted,
}: {
  entity: api.Entity
  onChanged: (e: api.Entity) => void
  onDeleted: (id: number) => void
}) {
  const [target, setTarget] = useState(entity.proposed_target)

  return (
    <div
      className={`flex items-center gap-2 border-b border-zinc-100 py-1.5 text-sm dark:border-zinc-800 ${
        entity.approved ? 'opacity-60' : ''
      }`}
    >
      <span className="w-8 shrink-0 text-right text-xs text-zinc-400">{entity.frequency}</span>
      <span className="w-40 shrink-0 truncate font-mono text-xs" title={entity.name}>
        {entity.name}
      </span>
      <select
        className={`${inputCls} w-28`}
        value={entity.entity_type}
        onChange={(e) => void api.updateEntity(entity.id, { entity_type: e.target.value }).then(onChanged)}
      >
        {TYPES.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
      <input
        className={`${inputCls} flex-1`}
        value={target}
        onChange={(e) => setTarget(e.target.value)}
        onBlur={() => {
          if (target !== entity.proposed_target)
            void api.updateEntity(entity.id, { proposed_target: target }).then(onChanged)
        }}
        placeholder="перевод (пусто = не переводить)"
      />
      {entity.approved ? (
        <span className="w-24 shrink-0 text-center text-xs text-emerald-600">✓ в словаре</span>
      ) : (
        <button
          onClick={() => void api.approveEntity(entity.id).then(onChanged)}
          className="w-24 shrink-0 rounded bg-emerald-600 px-2 py-1 text-xs font-medium text-white hover:bg-emerald-700"
        >
          Утвердить
        </button>
      )}
      <button
        onClick={() => void onDeleted(entity.id)}
        className="shrink-0 rounded border border-red-300 px-2 py-0.5 text-xs text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
      >
        ✕
      </button>
    </div>
  )
}

export function EntitiesPanel({ onBack }: { onBack: () => void }) {
  const [entities, setEntities] = useState<api.Entity[]>([])
  const [providers, setProviders] = useState<api.ProviderInfo[]>([])
  const [providerId, setProviderId] = useState<number | null>(null)
  const [model, setModel] = useState('')
  const [job, setJob] = useState<api.ExtractStatus | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const esRef = useRef<EventSource | null>(null)

  async function reload() {
    setEntities(await api.listEntities())
  }

  useEffect(() => {
    api.listEntities().then(setEntities).catch(() => setEntities([]))
    api
      .listProviders()
      .then((ps) => {
        setProviders(ps)
        const first = ps[0]
        if (first) {
          setProviderId(first.id)
          setModel(first.default_model ?? 'claude-opus-4-8')
        }
      })
      .catch(() => {})
    return () => {
      esRef.current?.close()
    }
  }, [])

  async function extract() {
    if (providerId == null) {
      setError('Сначала добавьте провайдера в Настройках.')
      return
    }
    setError(null)
    setRunning(true)
    setJob(null)
    try {
      const { job_id } = await api.startExtract(providerId, model)
      const es = new EventSource(api.extractEventsUrl(job_id))
      esRef.current = es
      es.onmessage = (e) => {
        const update: api.ExtractStatus = JSON.parse(e.data)
        setJob(update)
        if (TERMINAL.includes(update.status)) {
          es.close()
          esRef.current = null
          setRunning(false)
          void reload()
        }
      }
      es.onerror = () => {
        es.close()
        esRef.current = null
        setRunning(false)
      }
    } catch (e) {
      setRunning(false)
      setError(e instanceof Error ? e.message : 'Не удалось запустить извлечение')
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
        <h2 className="text-lg font-semibold">Сущности ({entities.length})</h2>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-zinc-200 p-2 dark:border-zinc-700">
        <select
          className={inputCls}
          value={providerId ?? ''}
          onChange={(e) => {
            const id = Number(e.target.value)
            setProviderId(id)
            const p = providers.find((x) => x.id === id)
            if (p?.default_model) setModel(p.default_model)
          }}
        >
          {providers.length === 0 && <option value="">нет провайдеров</option>}
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} · {PROVIDER_LABELS[p.provider_type]}
            </option>
          ))}
        </select>
        <input
          className={`${inputCls} w-48`}
          value={model}
          onChange={(e) => setModel(e.target.value)}
          placeholder="модель"
        />
        <button
          onClick={() => void extract()}
          disabled={running}
          className="rounded-md bg-violet-600 px-3 py-1 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          {running ? 'Извлечение…' : 'Извлечь сущности'}
        </button>
        {job && (
          <span className="text-xs text-zinc-500">
            {job.done}/{job.total} · найдено {job.written} · {job.status}
            {job.error ? ` — ${job.error}` : ''}
          </span>
        )}
      </div>

      {error && (
        <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {job && job.total > 0 && (
        <div className="mb-3 h-1.5 w-full overflow-hidden rounded bg-zinc-200 dark:bg-zinc-800">
          <div
            className="h-full bg-violet-500 transition-all"
            style={{ width: `${(job.done / job.total) * 100}%` }}
          />
        </div>
      )}

      <div className="rounded-lg border border-zinc-200 px-3 py-1 dark:border-zinc-700">
        {entities.length === 0 && (
          <div className="py-6 text-center text-sm text-zinc-400">
            Сущностей пока нет. Нажмите «Извлечь сущности», чтобы найти имена и термины.
          </div>
        )}
        {entities.map((entity) => (
          <EntityRow
            key={`${entity.id}:${entity.entity_type}:${entity.proposed_target}:${entity.approved}`}
            entity={entity}
            onChanged={(updated) =>
              setEntities((prev) => prev.map((e) => (e.id === updated.id ? updated : e)))
            }
            onDeleted={async (id) => {
              await api.deleteEntity(id)
              setEntities((prev) => prev.filter((e) => e.id !== id))
            }}
          />
        ))}
      </div>
    </div>
  )
}
