Create a light weight web app to allow viewing the notes.

## Requirements

* The app should be a single page app with 3 main sections:
    * Notes list
    * Note content
    * Side panel with most popular tags and most common words
* Should show last 12 notes
* Should allow to search
* Should allow to filter by tags
* Should allow to sort by date

## Design: Minimal Card-Based Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│                                                                         │
│   Notes MCP                                                             │
│                                                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ 🔍 Search notes...                              [Date ▼] [Tags] │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│   Tags: [python] [tutorial] [meeting] [project] [notes] [+3 more]       │
│                                                                         │
│   ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────┐ │
│   │ Python Guide        │  │ Meeting Notes       │  │ Quick Tip       │ │
│   │ ─────────────       │  │ ─────────────       │  │ ─────────────   │ │
│   │ Python is a         │  │ Discussed project   │  │ Remember to     │ │
│   │ versatile...        │  │ timeline and...     │  │ check the...    │ │
│   │                     │  │                     │  │                 │ │
│   │ python tutorial     │  │ meeting project     │  │ reminder        │ │
│   │ Jan 22              │  │ Jan 21              │  │ Jan 20          │ │
│   └─────────────────────┘  └─────────────────────┘  └─────────────────┘ │
│                                                                         │
│   ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────┐ │
│   │ ...                 │  │ ...                 │  │ ...             │ │
│   └─────────────────────┘  └─────────────────────┘  └─────────────────┘ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘

               ↓ Click a card to expand ↓

┌─────────────────────────────────────────────────────────────────────────┐
│  ← Back                                              Python Guide       │
│  ───────────────────────────────────────────────────────────────────── │
│                                                                         │
│  # Python Guide                                     STATS               │
│                                                     ─────               │
│  Python is a versatile programming language.       Top words:          │
│                                                     • python (5)        │
│  ## Key Features                                    • code (3)          │
│  - Easy to learn                                    • learn (2)         │
│  - Large ecosystem                                                      │
│                                                     Tags:               │
│  ```python                                          [python] [tutorial] │
│  print("Hello, World!")                                                 │
│  ```                                                                    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Tech Stack

### Frontend
- **Svelte** (~5KB runtime) - Compile-time reactivity, minimal bundle size
- **marked** - Markdown rendering
- **Vite** - Fast build tool with HMR for development

### Backend
- **FastAPI** - Async Python web framework with auto-generated docs

### Structure
```
notes_mcp/
├── web/
│   ├── app.py              # FastAPI server
│   └── frontend/
│       ├── package.json
│       ├── vite.config.js
│       ├── index.html
│       └── src/
│           ├── App.svelte      # Main app component
│           ├── main.js         # Entry point
│           ├── app.css         # Global styles
│           └── lib/
│               ├── NoteList.svelte
│               ├── NoteCard.svelte
│               ├── NoteDetail.svelte
│               ├── SearchBar.svelte
│               ├── TagFilter.svelte
│               └── api.js      # API client
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/notes` | GET | List notes (supports `?limit=12&search=&tags=&sort=date`) |
| `/api/notes/{ulid}` | GET | Get single note with content |
| `/api/tags` | GET | Get all tags with counts |
| `/api/stats` | GET | Get word frequency stats |

## Why This Stack

- **Portable** - Svelte works with Capacitor (mobile) and Tauri (desktop)
- **Lightweight** - ~5KB runtime, smaller than React/Vue
- **Fast** - Compile-time reactivity, no virtual DOM overhead
- **Simple** - Svelte syntax is close to plain HTML/JS
- **Future-proof** - Easy upgrade path to native mobile/desktop apps

## Development

```bash
# Start FastAPI backend
cd notes_mcp/web && uvicorn app:app --reload --port 8000

# Start Svelte frontend (in another terminal)
cd notes_mcp/web/frontend && npm run dev
```

## Production Build

```bash
# Build frontend
cd notes_mcp/web/frontend && npm run build

# Static files are output to frontend/dist/
# FastAPI serves them from /
```

## Mobile/Desktop Path

The Svelte frontend can be wrapped for native platforms:

- **Mobile (iOS/Android)**: Use Capacitor to wrap the web app
- **Desktop (macOS/Windows/Linux)**: Use Tauri for a lightweight native wrapper

Both options reuse 90%+ of the Svelte codebase.
