# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Set up development environment
just dev-setup          # creates venv, installs deps

# Run tests
just test               # pytest tests/ -v
just test-cov           # with coverage report

# Run a single test
source venv/bin/activate && pytest tests/test_search_engine.py::TestHybridSearch::test_hybrid_search_combines_results -v

# Run a test class
source venv/bin/activate && pytest tests/test_semantic_engine.py::TestSemanticEngine -v

# Run with pattern match
source venv/bin/activate && pytest -k "semantic_index" -v

# Run the MCP server
just server             # python -m notes_mcp.server

# Index management
just rebuild            # rebuild CSV + FAISS index
just validate           # validate index integrity

# Web viewer
just web-install        # npm install frontend deps
just web                # build + serve at localhost:8000
just web-dev            # hot-reload frontend at localhost:5173 (run just web-server in parallel)
```

## Architecture

### Module responsibilities

| Module | Role |
|---|---|
| `server.py` | MCP server entry point; exposes four tools (`create_note`, `get_note`, `find_note`, `search_note`) via the `mcp` library |
| `note_manager.py` | High-level orchestration: creates/updates/deletes notes and keeps all three storage layers in sync |
| `index_manager.py` | SQLite + FTS5 index; migrated from CSV — all metadata queries go through here |
| `search_engine.py` | Keyword/fuzzy search (`rapidfuzz`), recency boost, field weights; also hosts `TextAnalyzer` for summaries/keywords |
| `semantic_engine.py` | FAISS + `sentence-transformers` (`bge-small-en-v1.5`, 384-dim); gracefully disabled when deps are absent |
| `note.py` | `Note` dataclass; handles filename encoding, frontmatter parsing, and file I/O |
| `config.py` | YAML config + env-var overrides (`NOTES_DIR`, `SEARCH_MAX_RESULTS`, etc.) |
| `web/` | FastAPI backend + Svelte/Vite frontend for browser-based note browsing |

### Storage layers (three independent stores)

1. **Markdown files** — `<ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md` with YAML frontmatter. Source of truth for note content.
2. **SQLite index** — `.notes_index.db` with FTS5 virtual table; replaces the older `.notes_index.csv`. Protected by a file lock for concurrent writes.
3. **FAISS semantic index** — `.semantic_index.faiss` + `.semantic_metadata.json`. Optional; `SemanticEngine.is_enabled()` returns `False` when `faiss` or `sentence-transformers` are not installed.

The two indexes are updated independently by `NoteManager` with no transactional guarantee. A crash between writes can leave them out of sync; use `notes-mcp --rebuild-index` to recover.

### Search pipeline

`SearchEngine.search_notes()` runs keyword and semantic paths in parallel and merges by weighted sum (default 50/50):

- **Keyword**: loads all notes from SQLite, scores per field with `rapidfuzz` (`partial_ratio` + `token_set_ratio`), applies field weights (title ×3, tags ×2, summary ×1.5, content ×1) and a recency boost (≤+20%).
- **Semantic**: encodes query with `bge-small-en-v1.5`, brute-force L2 nearest-neighbour in FAISS, converts distance to similarity score.

### Note file naming

`<ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md`

Example: `01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I3_20260120143000_meeting_notes.md`

Tags in frontmatter use semicolons as separators: `tags: project;meeting;urgent`

## Testing notes

- Tests use `tempfile.TemporaryDirectory` fixtures; no persistent state between runs.
- First run of semantic tests downloads ~22 MB model to `~/.cache/huggingface`; subsequent runs use the cache.
- Semantic tests are slow (~3 minutes total first run). Run `pytest -k "not semantic"` to skip them during rapid iteration.
- `pyproject.toml` enables `asyncio_mode = "auto"` and adds `--cov` by default; coverage report is always generated.
