# AGENT.md — Handoff for HyperNovelTranslator

Read this first if you're picking up development with no prior context. It captures
the goal, stack, layout, conventions, current status, and what to do next.

## What this is

A professional **desktop AI literary translator** (Windows, local-first). Translates
novels/stories/scripts between **any configurable language pair** (not RU-only),
preserving the author's style, atmosphere, character voices, and emotional tone.
Provider-agnostic: cloud APIs (Claude, OpenAI, Gemini, DeepSeek, Mistral, OpenRouter)
**and** local models (Ollama / LM Studio / any OpenAI-compatible server), with
switching and fallback.

**Core principle (non-negotiable):** NEVER translate chapters independently. A
*Context Builder* injects the glossary slice, rolling summary of prior chapters, the
last N translated segments, and approved decisions into every translation request.
Hierarchy: `Project → Chapter → Segment → Translation (+ Version history)`.

The user (Baste, Russian-speaking) wants: resolve ambiguities → approve architecture
→ approve task breakdown → build. **Always get task-breakdown approval before
starting a new stage.** Communicate in Russian.

## Stack (approved; do not change without asking)

- Backend/core: **Python 3.13 + FastAPI**, package `hnt` (src layout) under `backend/`.
  Deps via **uv**. Lint **ruff**, types **mypy (strict)**, tests **pytest**.
- DB: **SQLite + SQLAlchemy 2.0 + Alembic**. One app DB (`%APPDATA%/HyperNovelTranslator/app.db`,
  Alembic-managed) + one **`.hnt` file per project** (created from models; schema version
  in `PRAGMA user_version`; forward-migrated by `hnt/db/project_migrate.py`).
- Desktop shell: **PyWebview (WebView2)** — `hnt/desktop.py` runs the backend in-process
  on a free port serving UI+API on one origin, opens a native window, exposes native
  file dialogs via `window.pywebview.api`.
- Frontend: **React + TypeScript + Vite + Tailwind v4** under `frontend/`. State: Zustand.
  Editor uses plain textareas for now (CodeMirror planned). API base is relative `/api`
  (Vite proxies to backend in dev; same-origin in prod).
- Secrets: **OS keyring** (Windows Credential Manager) — API keys never in the DB, only a
  `key_ref`.
- Packaging: **PyInstaller** one-folder (`backend/packaging/hnt.spec`).

### Claude / LLM constraints (verified — see the `claude-api` skill before LLM work)
- Default model `claude-opus-4-8`. Model IDs: opus `claude-opus-4-8`, sonnet
  `claude-sonnet-4-6`, haiku `claude-haiku-4-5`, fable `claude-fable-5`. No date suffixes.
- **Claude Opus 4.7/4.8 reject `temperature`/`top_p`/`top_k`/`budget_tokens` (HTTP 400).**
  The Claude adapter (`hnt/providers/llm/claude.py`) deliberately omits sampling params.
  OpenAI-compatible adapter passes `temperature` only when provided.
- Both `anthropic` and `openai` SDKs auto-retry 429/5xx — no `tenacity`.
- Pricing $/1M (in/out): Opus 4.8 5/25, Sonnet 4.6 3/15, Haiku 4.5 1/5, Fable 5 10/50,
  gpt-4o 2.5/10, gpt-4o-mini 0.15/0.6, deepseek-chat 0.27/1.10. User-editable.

## Run & test

Easiest (Windows, double-click): **`setup.bat`** once (uv sync + npm install + build),
then **`start.bat`** to build the frontend and launch the desktop window.

```bash
# Backend checks (run from backend/)
cd backend
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest -q

# Frontend checks (from frontend/)
cd frontend
npm install
npm run lint && npm run build       # build also = tsc typecheck

# Dev: two terminals (backend API :8756 + Vite :5173 proxying /api)
./scripts/dev.ps1
# Desktop window (serves built frontend/dist + API on a free port):
cd backend; uv run hnt
# Build .exe:
./scripts/build.ps1   # → backend/dist/HyperNovelTranslator/HyperNovelTranslator.exe
```

**Always keep ruff + mypy(strict) + pytest green on the backend and eslint + build green
on the frontend.** Rebuild `frontend/dist` (`npm run build`) before launching the desktop
app if you changed the UI. App logs: `%APPDATA%/HyperNovelTranslator/logs/hnt.log`.

## Repo layout (backend `hnt/`)

- `api/app.py` — FastAPI factory (lifespan: migrate app DB, load price overrides; serves
  `frontend/dist` at `/`). Routers under `/api`: `routes/{health,projects,providers,
  translation,content,settings}.py`.
- `config.py`, `logging.py` (structlog), `paths.py` (app-data dirs, `frontend_dist_dir`).
- `db/` — `base.py` (AppBase/ProjectBase + TimestampMixin), `app_models.py`
  (ProviderConfig/Setting/RecentProject), `project_models.py` (Project/Chapter/Segment/
  Translation/Version/TranslationMemory/TranslationRun + enums; `PROJECT_SCHEMA_VERSION`),
  `engine.py` (SQLite WAL + FK pragmas, session factories, create/open project DB),
  `migrate.py` (Alembic app DB), `project_migrate.py` (forward-migrate `.hnt`), `migrations/`.
- `projects/manager.py` — single active project (create/open/close, recent,
  integrity-check + backup-on-open, runs `project_migrate`).
- `providers/` — `types.py` (ProviderType enum + defaults), `keys.py` (keyring),
  `service.py` (CRUD), `connection.py` (test). `providers/llm/` — Provider Layer:
  `base.py` (TranslationProvider protocol, Usage/CompletionResult/stream events),
  `claude.py`, `openai_compat.py`, `factory.py` (build_provider; Ollama gets `/v1`),
  `fallback.py`.
- `importing/` — TXT/MD/DOCX parsers + segmentation (chapters/paragraphs/dialogue) → DB.
- `translation/` — `prompts.py` (literary system prompt, modes, style), `context.py`
  (Context Builder: glossary slice, summary, prior pairs, token budget, numbered batches),
  `parsing.py` (parse `[N]` output), `chunking.py`, `pricing.py`, `engine.py` (translate
  batch + per-segment fallback), `runner.py` (execute_run over chapter/book/segment,
  versions, rolling summaries), `run_manager.py` (asyncio task per run, SSE fan-out,
  cancel, `active_run_for_chapter`), `summary.py`.
- `content/service.py` — editor reads (chapter segments + current translation) + manual
  edit (version snapshot, EDITED status).
- `stats/service.py` — book token/cost totals + completion-cost forecast.
- `settings/prices.py` — persist price overrides in app DB; apply to runtime `pricing`.
- `exporting/service.py` — render translation to TXT/DOCX.
- `knowledge/` — Stage 2: `service.py` (CRUD for `GlossaryEntry` + `KnowledgeEntity`,
  `upsert_glossary`, `approve_entity` → creates a glossary entry from name→proposed_target),
  `io.py` (glossary CSV/JSON import/export), `candidates.py` (offline capitalized/frequency
  prefilter), `extraction.py` (LLM classify+translate candidates → entities), `extraction_manager.py`
  (background job + SSE + cancel, like run_manager). Glossary feeds the Context Builder
  (`context.py` `GlossaryItem`, priority over TranslationMemory + a "keep verbatim" list).
  Routes: `routes/glossary.py`, `routes/entities.py` (entities CRUD/approve + `/entities/extract*`).
  `KnowledgeEntity.proposed_target` added at schema v4.

Frontend `src/`: `api/client.ts` (typed API), `api/native.ts` (PyWebview dialogs +
prompt fallback), `store/appStore.ts`, `components/{AppLayout,Sidebar,ChapterEditor,
PricesEditor,GlossaryEditor,EntitiesPanel,CharactersPanel,TranslationSettings}.tsx`,
`pages/{StartPage,ProjectPage,SettingsPage}.tsx`. ProjectPage header opens the chapter
editor / Стиль (TranslationSettings) / Персонажи (CharactersPanel) / Сущности (EntitiesPanel)
/ Словарь (GlossaryEditor) / Экспорт / Импорт.

## Status (you are here)

- **Stages 0, 1, 2, 3, 4 — DONE** and committed. The full literary-translation loop works
  end-to-end (verified live with DeepSeek + LM Studio): create project → import TXT/DOCX →
  manage glossary / extract+approve entities / character cards / style settings + analyzer →
  translate chapter with full context + live SSE progress → edit → QA (offline + AI) →
  model comparison → export.
- **Stage 4 (quality & comparison) — DONE** (4.1–4.5): offline consistency checker
  (`qa/consistency.py`), LLM AI-QA review (`qa/ai_review.py` + `ai_review_manager.py`, SSE),
  persisted QA reports + issue statuses (`qa/reports.py`, schema **v6** QAReport/QAIssue),
  per-segment model comparison (`comparison/service.py`, parallel variants), and fallback
  hardening (`providers/llm/fallback.py` `ChainProvider` + per-target models + aggregated
  `AllProvidersFailedError`; wired into translation runs via optional fallback provider/model).
  UI: ProjectPage "Проверка" → QaPanel (offline + AI tabs, saved reports, issue statuses);
  ChapterEditor ⚖ per-segment compare modal + optional "резерв" provider selector.
- **Stage 5 (formats & scale) — DONE (5.1–5.8).** Import registry
  (`importing/service.py` register_importer); importers EPUB/FB2/HTML (`blocks.py` shared),
  RTF (striprtf), PDF text layer (`pdf_import.py`, PyMuPDF; `ScannedPdfError` on scans).
  Structural export EPUB/HTML/MD/RTF (`exporting/markup.py` + `epub_export.py`,
  `exporting/types.Book`). OCR (`hnt/ocr/`: engine interface + RapidOCR default / Tesseract /
  cloud stub, lazy-optional behind `is_available()`; `service.ocr_document` renders pages →
  recognize → ParsedBook; `manager.py` background job+SSE; `routes/ocr.py`; deps are the
  optional `ocr` extra). Batch import (`import_paths`, `/projects/import-batch`, multi-file/
  folder native dialogs). PDF output: reflowed `.pdf` exporter (`exporting/pdf_export.py`,
  `fitz.Story` + bundled `assets/fonts/DejaVuSans.ttf`) and PDF **overlay**
  (`overlay/service.py`: re-extract source-PDF blocks, redact originals, draw translation
  with shrink/spill modes + overflow report; `POST /projects/export-overlay`). UI:
  ProjectPage "Пакетно"/"OCR"/"PDF-оверлей" buttons + OcrModal. Font ships via spec datas
  (`hnt/assets`) and `_font_dir()` resolves `sys._MEIPASS` when frozen.
- **Stage 6 (versions & editing) — DONE (6.1–6.4).** 6.1 version history + rollback
  (`content/versions.py`, `GET /segments/{id}/versions`, `POST .../restore/{n}`; reuses
  `save_translation` so a restore is itself undoable). 6.2 word-diff highlighting
  (`frontend/src/lib/diff.ts` LCS; VersionsModal "Сравнить"). 6.3 per-segment comments
  (`Comment` model schema **v7**, `content/comments.py`, `routes/comments.py`; SegmentView
  gains `comment_count`; 💬 badge + CommentsModal). 6.4 smart search/replace
  (`hnt/search/`: `service.search`/`replace_all`, `morphology.py` pymorphy3 word-form
  expansion; `routes/search.py` `/search`, `/search/replace`, `/search/capabilities`;
  replace is literal + versioned; SearchPanel UI, ProjectPage "Поиск" button). Deps:
  pymorphy3 + pymorphy3-dicts-ru (core).
- **Stage 7 (cloud & release) — DONE (7.1–7.6).** 7.1 toasts (`store/toastStore` + Toaster)
  + autosave flash. 7.2 editor perf (content-visibility + memo + stable callbacks). 7.3
  manual backup/restore (`backup.restore_from`, `/projects/restore`, BackupsModal). 7.4
  synced-folder conflict lock (`projects/sync.py`, `/projects/sync-status`, warn toast). 7.5
  installer + portable + CI (`packaging/installer.iss` Inno, `hnt.spec` mac BUNDLE,
  `scripts/build.ps1`, `.github/workflows/release.yml`, `packaging/README.md`). 7.6
  auto-update (`hnt/update.py` GitHub Releases check, `/update/check`, AppLayout banner;
  repo via `HNT_UPDATE_REPO`, default `Baste/HyperNovelTranslator`). **Cloud = folder-sync
  only (no own server); licensing deferred; code signing deferred.**
- **ALL planned stages (0–7) are complete.** Backend **139 tests** green; ruff + mypy strict
  clean; frontend eslint + build green. Remaining real-world steps are operational, not
  coded here: produce signed builds, set the actual GitHub repo for updates, optional OCR
  bundling (`uv sync --extra ocr`), and live multi-provider testing.

### Recently resolved
- **Providers-empty-on-restart** was a one-off (re-adding persists fine); root cause was the
  sandbox app-data split (see gotcha), not an app bug. The temporary "Диагностика"/`diag()`
  probe in `SettingsPage.tsx` has been **removed**; the "↻ Обновить" button stays.

### Git
- Branch `main`: inaugural commit only (Stage 0 + 1.1–1.4).
- Branch **`stage-1-translation-core`** (current, where all work lives): everything since is
  committed here (Stage 1.5–3.4 + fixes). Latest: `b5dfe91`. **Everything is committed —
  working tree clean.** Commit only when the user asks; branch before committing (don't
  commit straight to `main`).
- Commit message footer: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.

## Roadmap (build in stages; produce a detailed task breakdown and get approval
before starting each stage — Stages 0/1/2/3 are broken down + done; Stage 4 is next)

The canonical full requirements are the user's original brief (the TZ). Every TZ
feature maps into the stages below — keep this list as the master scope checklist.

- **Stage 0 — Scaffold.** DONE.
- **Stage 1 — Translation core.** DONE. Project + import (TXT/DOCX) + segmentation +
  Provider Layer + Context Builder + engine (background runs, SSE, cancel) + side-by-side
  editor + token/cost stats + TXT/DOCX export.
- **Stage 2 — Knowledge base + glossary. DONE** (2.1–2.6). Auto-apply works via
  glossary→Context Builder; source-side glossary highlight in the editor. *Deferred:*
  inline highlight inside the editable translation field needs a rich editor (CodeMirror)
  — revisit when that lands. Entities
  (characters/places/orgs/terms/items/magic/events/world), glossary with "do not translate",
  CSV/JSON import-export, LLM entity auto-extraction (freq-prefiltered), approval screen,
  auto-apply book-wide + editor highlight, wire into Context Builder. Detailed below.
- **Stage 3 — Style & modes. DONE** (3.1–3.4). 3.4: Style Analyzer — `style/analyzer.py`
  runs one LLM pass over a book sample → `Project.style_profile` (`{summary}`), injected into
  the system prompt (`prompts.build_system_prompt(style_profile=...)`); `routes/style.py`
  (`/style`, `/style/analyze` — a direct awaited call, NOT a background/SSE job to stay lean),
  triggered from the "Стиль" panel.
- **Stage 3 detail (history).** 3.1: translation-settings
  UI/API (mode + style sliders → `Project`, flow into the system prompt;
  `projects/settings_service.py`, `/projects/settings`, `TranslationSettings.tsx`).
  3.2: character cards — `CharacterCard` model (schema v5), `characters/service.py`
  (CRUD + `seed_from_entities`), `routes/characters.py`, `CharactersPanel.tsx`
  (ProjectPage "Персонажи" button). 3.3: character cards feed the Context Builder
  (`context.py` `CharacterContext`, relevant by name/alias → "Character voices" block).
  Remaining: **3.4** Style Analyzer (LLM job → `Project.style_profile` → system prompt).
  Original plan: Style Analyzer (auto-detect genre, formality, narration
  style, per-character speech); translation modes (literal/literary/publishing/author/custom);
  style params (literariness, adaptation, emotionality, formality, humor, metaphors, slang,
  sentence length…); **character cards** (name, aliases, gender, age, speech traits, character)
  used in dialogue translation.
- **Stage 4 — Quality & comparison.** Consistency checker (names/titles/forms-of-address/
  terms across the book + report + quick fixes); AI **QA module** (lost fragments, meaning
  errors, pronouns, tense agreement, terminology → detailed report); **model comparison**
  (translate one fragment with several providers, pick/merge); fallback hardening.
- **Stage 5 — Formats & scale.** Import/export EPUB/FB2/RTF/HTML/Markdown; **PDF import**
  (text via PyMuPDF) + **OCR** for scans (PaddleOCR/Tesseract, multi-language, keep structure);
  **batch processing** (many books/chapters/folders); structured export preserving layout.
  (User explicitly deferred PDF to here — do NOT pull it forward.)
- **Stage 6 — Versions & editing.** Full project versioning (history, compare chapter
  versions, rollback); comments + change highlighting in the editor; **smart search-replace**
  across the book with case/word-form awareness (**pymorphy3** for Russian).
- **Stage 7 — Cloud & release.** Optional cloud sync (local ↔ cloud storage); UX/perf
  polish; Windows installer + auto-update.

Cross-cutting (already partly built, extend as needed): autosave + backup/restore (Stage 0.9),
cost/usage stats (Stage 1.7), secure key storage (Stage 0.7), provider switching/fallback
(Stage 1.3). The fixed literary system instruction from the TZ lives in
`hnt/translation/prompts.py`.

## Stage 2 plan (approved 2026-06-12)

Tasks 2.1→2.6, in order:
- **2.1** Models: `KnowledgeEntity` (type enum: character/place/org/term/item/magic/event/
  world; name, aliases, description, frequency, approved) + `GlossaryEntry` (source, target,
  `keep_original` flag, category, note). Bump `PROJECT_SCHEMA_VERSION` → 3 + project migration
  + CRUD service + tests.
- **2.2** Glossary CRUD + "do not translate" rules + import/export (**CSV + JSON**) + UI screen.
- **2.3** Entity auto-extraction: cheap offline frequency/heuristic prefilter → **LLM pass**
  (configured provider) to classify + propose translations, cost-bounded by top-N; run as a
  background job (reuse run_manager/SSE pattern).
- **2.4** Approval screen for extracted entities → approved entity + auto glossary entry.
- **2.5** Auto-apply approved decisions book-wide + highlight glossary terms in the editor.
- **2.6** Wire glossary into Context Builder (relevant slice + keep-original list, **priority
  over** TranslationMemory). `context.py` already injects `tm_entries`; extend it.

**Approved decisions:** (1) extraction is LLM-based with a frequency prefilter; (2) the
curated **Glossary** is separate from the auto-captured **TranslationMemory**, and the
Context Builder reads both with glossary first; (3) import/export formats are CSV + JSON.

## Gotchas

- Windows: killing `npm run dev` / `uv run hnt` via bash `kill` leaves orphans holding
  ports. Stop by port via PowerShell `Get-NetTCPConnection -LocalPort N` → `Stop-Process`,
  or by process name (`HyperNovelTranslator`, `hnt`). `uv sync`/PyInstaller fail if the app
  exe is still running.
- Vite dev binds IPv6 `::1` — use `http://localhost:5173`, not `127.0.0.1`.
- **Sandbox vs real app data (critical for debugging):** the assistant's Bash/PowerShell tools
  run inside the Claude desktop app's MSIX sandbox, where `%APPDATA%` is virtualized to
  `…\AppData\Local\Packages\Claude_*\LocalCache\Roaming\…`. So `uv run hnt-api`/`uv run hnt`
  launched from the tools read a DIFFERENT `app.db` than the user's `start.bat` (launched
  normally, outside the sandbox → real `%APPDATA%\Roaming\…`). A feature can "work for the
  assistant" (sandbox DB) but show empty for the user (real DB). Diagnose via an in-app probe
  (a temporary `fetch('/api/...')` alert inside the UI), not by reading the DB from the tools.
- LM Studio: use provider type **OpenAI** with Base URL ending in **`/v1`** (its OpenAI-
  compatible surface), NOT `/api/v1` (native API has no `/chat/completions`).
- Translation runs continue server-side regardless of UI; don't double-start.
- `desktop.main()` calls `os._exit(0)` after `webview.start()` returns so closing the window
  hard-terminates the process (server thread + WebView2 threads) and the launching console.
- mypy strict: annotate JSON columns as `Mapped[dict[str, Any]]`; passing `**dict[str,Any]`
  to the openai SDK typechecks (no ignore needed). Tests use `cast(AsyncAnthropic, fake)`.
- ruff prefers ternaries (SIM108) and `contextlib.suppress` (SIM105); the React
  `set-state-in-effect` rule dislikes sync `setState` in effects — fetch via `.then(...)`
  callbacks or reset-via-key instead.

## Memory & this doc

Persistent notes live in the agent memory dir (`MEMORY.md` index + `stack-decision.md`,
`project-plan.md`, `stage0-state.md`, `provider-layer.md`). Keep this AGENT.md and those in
sync as the project evolves.
