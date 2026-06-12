# HyperNovelTranslator

Профессиональный AI-переводчик художественной литературы (романы, рассказы, новеллы,
сценарии) с сохранением авторского стиля, атмосферы, характеров персонажей и
эмоциональной окраски текста.

Десктоп-приложение под Windows, работает локально. Поддерживает облачные модели
(OpenAI, Claude, Gemini, DeepSeek, Mistral, OpenRouter) и локальные через Ollama.

## Стек

- **Бэкенд / ядро:** Python 3.13 + FastAPI
- **БД:** SQLite + SQLAlchemy + Alembic (один `.hnt`-файл на проект)
- **Десктоп-оболочка:** PyWebview (WebView2)
- **Фронтенд:** React + TypeScript + Vite + Tailwind, CodeMirror 6
- **Хранение ключей:** OS Credential Manager (`keyring`)
- **Упаковка:** PyInstaller

## Структура

```
backend/    Python: FastAPI API, ядро перевода, десктоп-лаунчер
frontend/   React + TypeScript UI
docs/       Документация и заметки по архитектуре
```

## Разработка

Требуется: Python 3.13+, [uv](https://docs.astral.sh/uv/), Node 20+.

Быстрый старт (два терминала — бэкенд + Vite):

```powershell
./scripts/dev.ps1
```

Вручную:

```bash
# Бэкенд (API на http://127.0.0.1:8756)
cd backend && uv sync && uv run hnt-api

# Фронтенд (Vite на http://localhost:5173, проксирует /api на бэкенд)
cd frontend && npm install && npm run dev
```

Десктоп-окно поверх dev-сервера:

```powershell
cd backend; $env:HNT_DESKTOP_URL='http://localhost:5173'; uv run hnt
```

## Сборка (.exe)

```powershell
./scripts/build.ps1
# → backend/dist/HyperNovelTranslator/HyperNovelTranslator.exe
```

Сборка собирает фронтенд (`frontend/dist`) и упаковывает всё через PyInstaller
(спека: `backend/packaging/hnt.spec`).

## Проверки

```bash
cd backend
uv run ruff check . && uv run mypy src && uv run pytest -q   # бэкенд
cd ../frontend && npm run lint && npm run build              # фронтенд
```

## Статус

В разработке. Текущий этап: **0 — Каркас**.
