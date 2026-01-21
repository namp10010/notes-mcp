"""FastAPI web server for Notes MCP viewer."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from typing import Optional
import os

from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager
from notes_mcp.search_engine import SearchEngine, TextAnalyzer


app = FastAPI(title="Notes MCP Viewer", version="1.0.0")

# Initialise components
config = Config()
note_manager = NoteManager(config)
search_engine = SearchEngine(note_manager, config)
text_analyzer = TextAnalyzer(config)

# Static files path
FRONTEND_DIR = Path(__file__).parent / "frontend" / "dist"


@app.get("/api/notes")
async def list_notes(
    limit: int = Query(12, ge=1, le=100),
    search: Optional[str] = Query(None),
    tags: Optional[str] = Query(None),
    sort: str = Query("date", pattern="^(date|title)$"),
):
    """List notes with optional filtering and search."""
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    if search:
        # Use search engine for text search
        results = search_engine.search_notes(search, fuzzy=True)
        notes = [r.note for r in results]

        # Filter by tags if specified
        if tag_list:
            notes = [n for n in notes if any(t in n.tags for t in tag_list)]
    else:
        # Use note manager for listing
        if tag_list:
            notes = note_manager.find_notes(tags=tag_list)
        else:
            notes = note_manager.get_recent_notes(limit=limit * 2)

    # Sort
    if sort == "date":
        notes = sorted(notes, key=lambda n: n.updated_at, reverse=True)
    elif sort == "title":
        notes = sorted(notes, key=lambda n: n.title.lower())

    # Limit results
    notes = notes[:limit]

    return {
        "notes": [
            {
                "ulid": note.ulid,
                "title": note.title,
                "preview": _get_preview(note.content),
                "tags": note.tags,
                "created_at": note.created_at,
                "updated_at": note.updated_at,
            }
            for note in notes
        ],
        "total": len(notes),
    }


@app.get("/api/notes/{ulid}")
async def get_note(ulid: str):
    """Get a single note with full content."""
    note = note_manager.get_note(ulid)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")

    # Get word frequency for this note
    word_freq = text_analyzer.extract_frequent_words(note.content, max_words=10)

    return {
        "ulid": note.ulid,
        "title": note.title,
        "content": note.content,
        "tags": note.tags,
        "created_at": note.created_at,
        "updated_at": note.updated_at,
        "stats": {
            "word_count": len(note.content.split()),
            "top_words": [{"word": w, "count": c} for w, c in word_freq],
        },
    }


@app.get("/api/tags")
async def get_tags():
    """Get all tags with note counts."""
    all_notes = note_manager.find_notes()
    tag_counts = {}

    for note in all_notes:
        for tag in note.tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    # Sort by count descending
    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "tags": [{"name": name, "count": count} for name, count in sorted_tags],
        "total": len(sorted_tags),
    }


@app.get("/api/stats")
async def get_stats():
    """Get global statistics."""
    stats = note_manager.get_statistics()
    all_notes = note_manager.find_notes()

    # Aggregate word frequency across all notes
    all_content = " ".join(note.content for note in all_notes)
    word_freq = text_analyzer.extract_frequent_words(all_content, max_words=20)

    return {
        "total_notes": stats["total_notes"],
        "total_size": stats["total_size"],
        "unique_tags": stats["unique_tags"],
        "date_range": stats["date_range"],
        "top_words": [{"word": w, "count": c} for w, c in word_freq],
    }


def _get_preview(content: str, max_length: int = 150) -> str:
    """Extract a preview from note content."""
    # Remove markdown headers and code blocks
    lines = content.split("\n")
    text_lines = []
    in_code_block = False

    for line in lines:
        if line.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        if line.startswith("#"):
            continue
        if line.strip():
            text_lines.append(line.strip())

    preview = " ".join(text_lines)
    if len(preview) > max_length:
        preview = preview[:max_length].rsplit(" ", 1)[0] + "..."

    return preview


# Serve static files if frontend is built
if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")

    @app.get("/{path:path}")
    async def serve_frontend(path: str):
        """Serve frontend files."""
        file_path = FRONTEND_DIR / path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIR / "index.html")


def main():
    """Run the web server."""
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
