import { useEffect, useState } from 'react'
import * as api from '../api/client'
import { PROVIDER_LABELS } from '../api/client'

const inputCls =
  'rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

const MODES: { value: string; label: string }[] = [
  { value: 'literal', label: 'Дословный' },
  { value: 'literary', label: 'Литературный' },
  { value: 'publishing', label: 'Издательский' },
  { value: 'author', label: 'Авторский' },
  { value: 'custom', label: 'Пользовательский' },
]

const SLIDERS: { key: string; label: string; low: string; high: string }[] = [
  { key: 'literariness', label: 'Литературность', low: 'проще', high: 'богаче' },
  { key: 'adaptation', label: 'Адаптация', low: 'ближе к оригиналу', high: 'сильнее адаптировать' },
  { key: 'emotionality', label: 'Эмоциональность', low: 'сдержанно', high: 'ярче' },
  { key: 'formality', label: 'Формальность', low: 'неформально', high: 'формально' },
  { key: 'humor', label: 'Юмор', low: 'сглаживать', high: 'сохранять' },
  { key: 'metaphors', label: 'Метафоры', low: 'упрощать', high: 'сохранять' },
  { key: 'slang', label: 'Сленг', low: 'нейтрализовать', high: 'передавать' },
]

export function TranslationSettings({ onBack }: { onBack: () => void }) {
  const [mode, setMode] = useState('literary')
  const [params, setParams] = useState<Record<string, number>>({})
  const [saved, setSaved] = useState(false)
  const [providers, setProviders] = useState<api.ProviderInfo[]>([])
  const [providerId, setProviderId] = useState<number | null>(null)
  const [model, setModel] = useState('')
  const [profile, setProfile] = useState<string | null>(null)
  const [analyzing, setAnalyzing] = useState(false)

  useEffect(() => {
    api
      .getProjectSettings()
      .then((s) => {
        setMode(s.translation_mode)
        setParams(s.style_params ?? {})
      })
      .catch(() => {})
    api.getStyleProfile().then((p) => setProfile(p.summary)).catch(() => {})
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
  }, [])

  async function analyze() {
    if (providerId == null) return
    setAnalyzing(true)
    try {
      const p = await api.analyzeStyle(providerId, model)
      setProfile(p.summary)
    } finally {
      setAnalyzing(false)
    }
  }

  function flashSaved() {
    setSaved(true)
    window.setTimeout(() => setSaved(false), 1200)
  }

  async function saveMode(value: string) {
    setMode(value)
    await api.updateProjectSettings({ translation_mode: value })
    flashSaved()
  }

  async function saveParam(key: string, value: number) {
    const next = { ...params, [key]: value }
    setParams(next)
    await api.updateProjectSettings({ style_params: next })
    flashSaved()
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
        <h2 className="text-lg font-semibold">Настройки перевода</h2>
        {saved && <span className="text-xs text-emerald-600">сохранено ✓</span>}
      </div>

      <div className="mb-5 rounded-lg border border-zinc-200 p-4 dark:border-zinc-700">
        <div className="mb-2 text-sm font-medium">Авто-анализ стиля</div>
        <div className="mb-2 flex flex-wrap items-center gap-2">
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
            onClick={() => void analyze()}
            disabled={analyzing}
            className="rounded-md bg-violet-600 px-3 py-1 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
          >
            {analyzing ? 'Анализ…' : 'Проанализировать стиль'}
          </button>
        </div>
        {profile ? (
          <p className="whitespace-pre-wrap rounded border border-zinc-200 bg-zinc-50 p-2 text-sm dark:border-zinc-700 dark:bg-zinc-800/50">
            {profile}
          </p>
        ) : (
          <p className="text-xs text-zinc-400">
            Профиль не определён. Анализатор оценит жанр, тип повествования, формальность и
            тон — они будут учитываться при переводе.
          </p>
        )}
      </div>

      <div className="mb-5 rounded-lg border border-zinc-200 p-4 dark:border-zinc-700">
        <label className="mb-1 block text-sm font-medium">Режим перевода</label>
        <div className="flex flex-wrap gap-2">
          {MODES.map((m) => (
            <button
              key={m.value}
              onClick={() => void saveMode(m.value)}
              className={`rounded-md border px-3 py-1.5 text-sm ${
                mode === m.value
                  ? 'border-violet-500 bg-violet-50 text-violet-700 dark:bg-violet-950/40 dark:text-violet-300'
                  : 'border-zinc-300 hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-700">
        <div className="mb-3 text-sm font-medium">Параметры стиля</div>
        <div className="space-y-4">
          {SLIDERS.map((s) => {
            const value = params[s.key] ?? 50
            return (
              <div key={s.key}>
                <div className="mb-1 flex items-center justify-between text-sm">
                  <span className="font-medium">{s.label}</span>
                  <span className="text-xs text-zinc-400">{value}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={value}
                  onChange={(e) => setParams({ ...params, [s.key]: Number(e.target.value) })}
                  onPointerUp={(e) => void saveParam(s.key, Number((e.target as HTMLInputElement).value))}
                  onKeyUp={(e) => void saveParam(s.key, Number((e.target as HTMLInputElement).value))}
                  className="w-full accent-violet-600"
                />
                <div className="flex justify-between text-[10px] text-zinc-400">
                  <span>{s.low}</span>
                  <span>{s.high}</span>
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
