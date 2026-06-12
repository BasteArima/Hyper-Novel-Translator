import { useEffect, useState } from 'react'
import * as api from '../api/client'

const inputCls =
  'w-full rounded border border-zinc-300 bg-white px-2 py-1 text-sm outline-none focus:border-violet-500 dark:border-zinc-600 dark:bg-zinc-800'

function CharacterCardItem({
  card,
  onChanged,
  onDeleted,
}: {
  card: api.CharacterCard
  onChanged: (c: api.CharacterCard) => void
  onDeleted: (id: number) => void
}) {
  const [name, setName] = useState(card.name)
  const [aliases, setAliases] = useState(card.aliases.join(', '))
  const [gender, setGender] = useState(card.gender ?? '')
  const [age, setAge] = useState(card.age ?? '')
  const [speech, setSpeech] = useState(card.speech ?? '')
  const [personality, setPersonality] = useState(card.personality ?? '')
  const [notes, setNotes] = useState(card.notes ?? '')
  const [saved, setSaved] = useState(false)

  async function save() {
    const updated = await api.updateCharacter(card.id, {
      name,
      aliases: aliases.split(',').map((a) => a.trim()).filter(Boolean),
      gender,
      age,
      speech,
      personality,
      notes,
    })
    onChanged(updated)
    setSaved(true)
    window.setTimeout(() => setSaved(false), 1200)
  }

  return (
    <div className="mb-3 rounded-lg border border-zinc-200 p-3 dark:border-zinc-700">
      <div className="mb-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} placeholder="имя" />
        <input className={inputCls} value={aliases} onChange={(e) => setAliases(e.target.value)} placeholder="псевдонимы (через запятую)" />
        <input className={inputCls} value={gender} onChange={(e) => setGender(e.target.value)} placeholder="пол" />
        <input className={inputCls} value={age} onChange={(e) => setAge(e.target.value)} placeholder="возраст" />
      </div>
      <textarea className={`${inputCls} mb-2`} rows={2} value={speech} onChange={(e) => setSpeech(e.target.value)} placeholder="особенности речи" />
      <textarea className={`${inputCls} mb-2`} rows={2} value={personality} onChange={(e) => setPersonality(e.target.value)} placeholder="характер" />
      <textarea className={`${inputCls} mb-2`} rows={1} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="заметки" />
      <div className="flex items-center gap-2">
        <button
          onClick={() => void save()}
          className="rounded-md bg-violet-600 px-3 py-1 text-sm font-medium text-white hover:bg-violet-700"
        >
          Сохранить
        </button>
        {saved && <span className="text-xs text-emerald-600">сохранено ✓</span>}
        <button
          onClick={() => void onDeleted(card.id)}
          className="ml-auto rounded border border-red-300 px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:border-red-800 dark:hover:bg-red-950"
        >
          Удалить
        </button>
      </div>
    </div>
  )
}

export function CharactersPanel({ onBack }: { onBack: () => void }) {
  const [cards, setCards] = useState<api.CharacterCard[]>([])
  const [name, setName] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  async function reload() {
    setCards(await api.listCharacters())
  }

  useEffect(() => {
    api.listCharacters().then(setCards).catch(() => setCards([]))
  }, [])

  async function add() {
    if (!name.trim()) return
    await api.addCharacter({ name: name.trim() })
    setName('')
    await reload()
  }

  async function seed() {
    const res = await api.seedCharacters()
    setNotice(`Создано карточек из персонажей: ${res.created}`)
    await reload()
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="rounded-md border border-zinc-300 px-2 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            ← Назад
          </button>
          <h2 className="text-lg font-semibold">Персонажи ({cards.length})</h2>
        </div>
        <button
          onClick={() => void seed()}
          className="rounded-md border border-zinc-300 px-3 py-1 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
        >
          Создать из персонажей (БЗ)
        </button>
      </div>

      {notice && (
        <div className="mb-3 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {notice}
        </div>
      )}

      <div className="mb-4 flex gap-2">
        <input
          className={inputCls}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Имя нового персонажа"
        />
        <button
          onClick={() => void add()}
          className="shrink-0 rounded-md bg-violet-600 px-4 py-1 text-sm font-medium text-white hover:bg-violet-700"
        >
          Добавить
        </button>
      </div>

      {cards.length === 0 && (
        <div className="rounded-lg border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-400 dark:border-zinc-700">
          Карточек пока нет. Добавьте вручную или создайте из найденных персонажей.
        </div>
      )}
      {cards.map((card) => (
        <CharacterCardItem
          key={card.id}
          card={card}
          onChanged={(updated) => setCards((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))}
          onDeleted={async (id) => {
            await api.deleteCharacter(id)
            setCards((prev) => prev.filter((c) => c.id !== id))
          }}
        />
      ))}
    </div>
  )
}
