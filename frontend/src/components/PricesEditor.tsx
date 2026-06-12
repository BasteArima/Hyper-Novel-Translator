import { useEffect, useState } from 'react'
import * as api from '../api/client'

const inputCls =
  'w-24 rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

function PriceRowEdit({
  row,
  onSaved,
}: {
  row: api.PriceRow
  onSaved: (rows: api.PriceRow[]) => void
}) {
  const [input, setInput] = useState(String(row.input_per_m))
  const [output, setOutput] = useState(String(row.output_per_m))
  const [busy, setBusy] = useState(false)

  const changed =
    Number(input) !== row.input_per_m || Number(output) !== row.output_per_m

  async function save() {
    setBusy(true)
    try {
      onSaved(await api.setPrice(row.model, Number(input), Number(output)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex items-center gap-2 border-b border-zinc-100 py-1.5 text-sm dark:border-zinc-800">
      <span className="flex-1 truncate font-mono text-xs">
        {row.model}
        {row.overridden && <span className="ml-1 text-violet-500">•</span>}
      </span>
      <input className={inputCls} value={input} onChange={(e) => setInput(e.target.value)} />
      <input className={inputCls} value={output} onChange={(e) => setOutput(e.target.value)} />
      <button
        onClick={() => void save()}
        disabled={!changed || busy}
        className="rounded border border-zinc-300 px-2 py-1 text-xs hover:bg-zinc-100 disabled:opacity-40 dark:border-zinc-600 dark:hover:bg-zinc-800"
      >
        Сохранить
      </button>
    </div>
  )
}

export function PricesEditor() {
  const [prices, setPrices] = useState<api.PriceRow[]>([])

  useEffect(() => {
    api.getPrices().then(setPrices).catch(() => setPrices([]))
  }, [])

  if (prices.length === 0) return null

  return (
    <div className="mt-8">
      <h2 className="mb-1 text-lg font-semibold">Цены моделей</h2>
      <p className="mb-3 text-sm text-zinc-500">
        USD за 1M токенов (вход / выход). Изменения применяются к новым переводам. • — переопределено.
      </p>
      <div className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-700">
        <div className="flex items-center gap-2 pb-1 text-xs font-semibold uppercase tracking-wide text-zinc-400">
          <span className="flex-1">Модель</span>
          <span className="w-24">вход</span>
          <span className="w-24">выход</span>
          <span className="w-[68px]" />
        </div>
        {prices.map((row) => (
          <PriceRowEdit
            key={`${row.model}:${row.input_per_m}:${row.output_per_m}`}
            row={row}
            onSaved={setPrices}
          />
        ))}
      </div>
    </div>
  )
}
