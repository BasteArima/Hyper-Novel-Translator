// Bridge to native file dialogs exposed by the PyWebview shell (task 0.5).
// Falls back to window.prompt() when running in a plain browser (dev without the
// desktop shell), so the UI stays usable everywhere.

interface PyWebviewApi {
  pick_save_file?: (defaultName?: string) => Promise<string | null>
  pick_open_file?: () => Promise<string | null>
  pick_import_file?: () => Promise<string | null>
  pick_import_files?: () => Promise<string[]>
  pick_folder?: () => Promise<string | null>
  pick_export_file?: (defaultName?: string) => Promise<string | null>
}

declare global {
  interface Window {
    pywebview?: { api: PyWebviewApi }
  }
}

export async function pickSaveFile(defaultName = 'book.hnt'): Promise<string | null> {
  const api = window.pywebview?.api
  if (api?.pick_save_file) return api.pick_save_file(defaultName)
  return window.prompt('Путь для нового проекта (.hnt):', defaultName) || null
}

export async function pickOpenFile(): Promise<string | null> {
  const api = window.pywebview?.api
  if (api?.pick_open_file) return api.pick_open_file()
  return window.prompt('Путь к проекту (.hnt):') || null
}

export async function pickImportFile(): Promise<string | null> {
  const api = window.pywebview?.api
  if (api?.pick_import_file) return api.pick_import_file()
  return window.prompt('Путь к документу (.txt / .md / .docx):') || null
}

export async function pickImportFiles(): Promise<string[]> {
  const api = window.pywebview?.api
  if (api?.pick_import_files) return api.pick_import_files()
  const one = window.prompt('Путь к документу (через ; для нескольких):')
  return one ? one.split(';').map((s) => s.trim()).filter(Boolean) : []
}

export async function pickFolder(): Promise<string | null> {
  const api = window.pywebview?.api
  if (api?.pick_folder) return api.pick_folder()
  return window.prompt('Путь к папке с книгами:') || null
}

export async function pickExportFile(defaultName = 'translation.docx'): Promise<string | null> {
  const api = window.pywebview?.api
  if (api?.pick_export_file) return api.pick_export_file(defaultName)
  return window.prompt('Путь для экспорта (.docx / .txt):', defaultName) || null
}
