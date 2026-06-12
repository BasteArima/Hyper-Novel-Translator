import { useEffect, useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS, type ProviderType } from '../api/client'
import { PricesEditor } from '../components/PricesEditor'

const PROVIDER_TYPES = Object.keys(PROVIDER_LABELS) as ProviderType[]

const inputCls =
  'w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

export function SettingsPage() {
  const [providers, setProviders] = useState<api.ProviderInfo[]>([])
  const [results, setResults] = useState<Record<number, api.ProviderTestResult | 'loading'>>({})
  const [error, setError] = useState<string | null>(null)

  const [type, setType] = useState<ProviderType>('claude')
  const [name, setName] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [busy, setBusy] = useState(false)

  async function reload() {
    try {
      setProviders(await api.listProviders())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка загрузки провайдеров')
    }
  }

  // Temporary diagnostic: shows exactly what the in-app fetch returns.
  async function diag() {
    try {
      const r = await fetch('/api/providers')
      const t = await r.text()
      window.alert(`status=${r.status} ok=${r.ok} len=${t.length}\n\n${t.slice(0, 400)}`)
    } catch (e) {
      window.alert('FETCH ERROR: ' + (e instanceof Error ? e.message : String(e)))
    }
  }

  useEffect(() => {
    void reload()
  }, [])

  async function add() {
    if (!name.trim()) {
      setError('Укажите название провайдера.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.createProvider({
        provider_type: type,
        name,
        base_url: baseUrl || null,
        default_model: model || null,
        api_key: apiKey || null,
      })
      setName('')
      setBaseUrl('')
      setModel('')
      setApiKey('')
      await reload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось добавить провайдера')
    } finally {
      setBusy(false)
    }
  }

  async function test(id: number) {
    setResults((r) => ({ ...r, [id]: 'loading' }))
    try {
      const res = await api.testProvider(id)
      setResults((r) => ({ ...r, [id]: res }))
    } catch (e) {
      setResults((r) => ({
        ...r,
        [id]: { ok: false, status: null, detail: e instanceof Error ? e.message : 'Ошибка', model_count: null },
      }))
    }
  }

  async function remove(id: number) {
    await api.deleteProvider(id)
    await reload()
  }

  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="mb-1 text-2xl font-semibold">Провайдеры моделей</h1>
      <p className="mb-3 text-sm text-zinc-500">
        Ключи хранятся в защищённом хранилище Windows (Credential Manager), а не в файлах проекта.
      </p>

      <div className="mb-4 flex gap-2">
        <button
          onClick={() => void reload()}
          className="rounded-md border border-zinc-300 px-3 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          ↻ Обновить
        </button>
        <button
          onClick={() => void diag()}
          className="rounded-md border border-zinc-300 px-3 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          Диагностика
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="mb-8 space-y-3">
        {providers.length === 0 && (
          <div className="rounded-md border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-400 dark:border-zinc-700">
            Пока нет ни одного провайдера. Добавьте ниже.
          </div>
        )}
        {providers.map((p) => {
          const res = results[p.id]
          return (
            <div
              key={p.id}
              className="flex items-center gap-3 rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
            >
              <div className="min-w-0 flex-1">
                <div className="font-medium">{p.name}</div>
                <div className="truncate text-xs text-zinc-500">
                  {PROVIDER_LABELS[p.provider_type]} · {p.base_url}
                  {p.default_model ? ` · ${p.default_model}` : ''}
                </div>
              </div>
              <span
                className={`rounded px-2 py-0.5 text-xs ${
                  p.has_key
                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                    : 'bg-zinc-100 text-zinc-500 dark:bg-zinc-800'
                }`}
              >
                {p.has_key ? 'ключ есть' : 'без ключа'}
              </span>
              {res && res !== 'loading' && (
                <span
                  className={`text-xs ${res.ok ? 'text-emerald-600' : 'text-red-600'}`}
                  title={res.detail}
                >
                  {res.ok ? `✓ ${res.model_count ?? ''}` : `✗ ${res.status ?? ''}`}
                </span>
              )}
              <button
                onClick={() => void test(p.id)}
                disabled={res === 'loading'}
                className="rounded border border-zinc-300 px-2 py-1 text-xs hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-600 dark:hover:bg-zinc-800"
              >
                {res === 'loading' ? '…' : 'Проверить'}
              </button>
              <button
                onClick={() => void remove(p.id)}
                className="rounded border border-red-300 px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
              >
                Удалить
              </button>
            </div>
          )
        })}
      </div>

      <h2 className="mb-3 text-lg font-semibold">Добавить провайдера</h2>
      <div className="space-y-3 rounded-lg border border-zinc-200 p-5 dark:border-zinc-700">
        <div className="flex gap-3">
          <div className="w-56">
            <label className="mb-1 block text-sm font-medium">Тип</label>
            <select
              className={inputCls}
              value={type}
              onChange={(e) => setType(e.target.value as ProviderType)}
            >
              {PROVIDER_TYPES.map((t) => (
                <option key={t} value={t}>
                  {PROVIDER_LABELS[t]}
                </option>
              ))}
            </select>
          </div>
          <div className="flex-1">
            <label className="mb-1 block text-sm font-medium">Название</label>
            <input
              className={inputCls}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Напр. «Мой Claude»"
            />
          </div>
        </div>

        <div className="flex gap-3">
          <div className="flex-1">
            <label className="mb-1 block text-sm font-medium">Base URL (необязательно)</label>
            <input
              className={inputCls}
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="по умолчанию для типа"
            />
          </div>
          <div className="flex-1">
            <label className="mb-1 block text-sm font-medium">Модель по умолчанию</label>
            <input
              className={inputCls}
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="напр. claude-opus-4-8"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium">
            API-ключ {type === 'ollama' && <span className="text-zinc-400">(не нужен для Ollama)</span>}
          </label>
          <input
            className={inputCls}
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="хранится в Credential Manager"
            autoComplete="off"
          />
        </div>

        <button
          onClick={() => void add()}
          disabled={busy}
          className="rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
        >
          Добавить
        </button>
      </div>

      <PricesEditor />
    </div>
  )
}
