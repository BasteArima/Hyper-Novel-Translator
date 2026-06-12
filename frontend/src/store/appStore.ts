import { create } from 'zustand'
import * as api from '../api/client'

type Theme = 'light' | 'dark'

function applyTheme(theme: Theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark')
}

function initialTheme(): Theme {
  const saved = localStorage.getItem('hnt-theme')
  if (saved === 'light' || saved === 'dark') return saved
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

interface AppState {
  theme: Theme
  health: api.Health | null
  current: api.ProjectInfo | null
  recent: api.RecentProjectInfo[]
  error: string | null

  init: () => Promise<void>
  toggleTheme: () => void
  refreshRecent: () => Promise<void>
  createProject: (data: api.ProjectCreate) => Promise<api.ProjectInfo>
  openProject: (path: string) => Promise<api.ProjectInfo>
  closeProject: () => Promise<void>
  setError: (message: string | null) => void
}

export const useAppStore = create<AppState>((set, get) => ({
  theme: initialTheme(),
  health: null,
  current: null,
  recent: [],
  error: null,

  init: async () => {
    applyTheme(get().theme)
    try {
      const health = await api.getHealth()
      set({ health })
    } catch {
      set({ error: 'Не удалось подключиться к ядру (backend).' })
    }
    await get().refreshRecent()
    try {
      set({ current: await api.getCurrent() })
    } catch {
      set({ current: null })
    }
  },

  toggleTheme: () => {
    const theme: Theme = get().theme === 'dark' ? 'light' : 'dark'
    localStorage.setItem('hnt-theme', theme)
    applyTheme(theme)
    set({ theme })
  },

  refreshRecent: async () => {
    try {
      set({ recent: await api.listRecent() })
    } catch {
      // ignore; recent list is non-critical
    }
  },

  createProject: async (data) => {
    const info = await api.createProject(data)
    set({ current: info, error: null })
    await get().refreshRecent()
    return info
  },

  openProject: async (path) => {
    const info = await api.openProject(path)
    set({ current: info, error: null })
    await get().refreshRecent()
    return info
  },

  closeProject: async () => {
    await api.closeProject()
    set({ current: null })
  },

  setError: (message) => set({ error: message }),
}))
