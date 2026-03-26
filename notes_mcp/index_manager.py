"""
Index management for Notes MCP server.

Uses SQLite with FTS5 for fast full-text search and efficient storage.
"""

import csv
import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import logging

from .config import Config
from .note import Note
from .utils import ensure_directory

logger = logging.getLogger(__name__)


class IndexManager:
    """Manages the SQLite index for fast note retrieval."""

    def __init__(self, config: Config = None):
        """Initialize index manager.

        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self.index_file = self._get_index_file_path()

        # Ensure index directory exists
        ensure_directory(os.path.dirname(self.index_file))

        # Initialise database
        self._init_db()

        # Migrate from CSV if legacy file exists
        self._migrate_from_csv()

    def _get_index_file_path(self) -> str:
        """Get the path to the index file.

        Returns:
            Path to .notes_index.db file
        """
        notes_dir = self.config.get_notes_directory()
        return os.path.join(notes_dir, ".notes_index.db")

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with row factory set.

        Returns:
            sqlite3.Connection with Row factory
        """
        conn = sqlite3.connect(self.index_file)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        """Create tables, indexes, triggers, and set WAL mode."""
        conn = self._get_connection()
        try:
            conn.execute("PRAGMA journal_mode=WAL")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    ulid           TEXT PRIMARY KEY,
                    date_key       TEXT NOT NULL,
                    friendly_name  TEXT NOT NULL,
                    title          TEXT NOT NULL,
                    tags           TEXT NOT NULL DEFAULT '',
                    frequent_words TEXT NOT NULL DEFAULT '',
                    summary        TEXT NOT NULL DEFAULT '',
                    content        TEXT NOT NULL DEFAULT '',
                    file_path      TEXT NOT NULL DEFAULT '',
                    created_at     TEXT NOT NULL,
                    updated_at     TEXT NOT NULL,
                    last_accessed  TEXT NOT NULL,
                    file_size      INTEGER,
                    checksum       TEXT,
                    source_dir     TEXT NOT NULL DEFAULT '',
                    source_repo    TEXT NOT NULL DEFAULT '',
                    replaced_by    TEXT NOT NULL DEFAULT ''
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_notes_date_key
                ON notes(date_key)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_notes_updated_at
                ON notes(updated_at)
            """)

            # Check if FTS5 table already exists
            cursor = conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name='notes_fts'"
            )
            if cursor.fetchone() is None:
                conn.execute("""
                    CREATE VIRTUAL TABLE notes_fts USING fts5(
                        title, content, tags, summary,
                        content=notes,
                        content_rowid=rowid,
                        tokenize='porter unicode61'
                    )
                """)

                conn.execute("""
                    CREATE TRIGGER notes_ai AFTER INSERT ON notes BEGIN
                        INSERT INTO notes_fts(rowid, title, content, tags, summary)
                        VALUES (new.rowid, new.title, new.content, new.tags, new.summary);
                    END
                """)

                conn.execute("""
                    CREATE TRIGGER notes_ad AFTER DELETE ON notes BEGIN
                        INSERT INTO notes_fts(notes_fts, rowid, title, content, tags, summary)
                        VALUES ('delete', old.rowid, old.title, old.content, old.tags, old.summary);
                    END
                """)

                conn.execute("""
                    CREATE TRIGGER notes_au AFTER UPDATE ON notes BEGIN
                        INSERT INTO notes_fts(notes_fts, rowid, title, content, tags, summary)
                        VALUES ('delete', old.rowid, old.title, old.content, old.tags, old.summary);
                        INSERT INTO notes_fts(rowid, title, content, tags, summary)
                        VALUES (new.rowid, new.title, new.content, new.tags, new.summary);
                    END
                """)

            # Add new columns if they don't exist (for existing databases)
            cursor = conn.execute("PRAGMA table_info(notes)")
            columns = [row[1] for row in cursor]
            if 'source_dir' not in columns:
                conn.execute("ALTER TABLE notes ADD COLUMN source_dir TEXT NOT NULL DEFAULT ''")
            if 'source_repo' not in columns:
                conn.execute("ALTER TABLE notes ADD COLUMN source_repo TEXT NOT NULL DEFAULT ''")
            if 'replaced_by' not in columns:
                conn.execute("ALTER TABLE notes ADD COLUMN replaced_by TEXT NOT NULL DEFAULT ''")

            conn.commit()
        finally:
            conn.close()

    def _migrate_from_csv(self) -> None:
        """Detect legacy .notes_index.csv and import rows into SQLite."""
        notes_dir = self.config.get_notes_directory()
        csv_path = os.path.join(notes_dir, ".notes_index.csv")

        if not os.path.exists(csv_path):
            return

        logger.info(f"Migrating from CSV index: {csv_path}")
        conn = self._get_connection()
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        # Load content from .md file for FTS5
                        content = ''
                        file_path = row.get('file_path', '')
                        if file_path and os.path.exists(file_path):
                            try:
                                note_from_file = Note.from_file(file_path)
                                content = note_from_file.content
                            except Exception:
                                pass

                        conn.execute(
                            """INSERT OR IGNORE INTO notes
                               (ulid, date_key, friendly_name, title, tags,
                                frequent_words, summary, content, file_path,
                                created_at, updated_at, last_accessed,
                                file_size, checksum)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (
                                row['ulid'],
                                row['date_key'],
                                row['friendly_name'],
                                row['title'],
                                row.get('tags', ''),
                                row.get('frequent_words', ''),
                                row.get('summary', ''),
                                content,
                                row.get('file_path', ''),
                                row['created_at'],
                                row['updated_at'],
                                row['last_accessed'],
                                int(row['file_size']) if row.get('file_size') else None,
                                row.get('checksum') or None,
                            ),
                        )
                    except Exception as e:
                        logger.warning(f"Error migrating CSV row: {e}")
                        continue

            conn.commit()
        finally:
            conn.close()

        # Rename CSV to .bak
        bak_path = csv_path + ".bak"
        try:
            os.rename(csv_path, bak_path)
            logger.info(f"Renamed CSV to {bak_path}")
        except OSError as e:
            logger.warning(f"Could not rename CSV: {e}")

        # Remove lock file if present
        lock_path = csv_path + ".lock"
        if os.path.exists(lock_path):
            try:
                os.remove(lock_path)
            except OSError:
                pass

    @staticmethod
    def _sanitise_fts_query(query: str) -> str:
        """Wrap each word in double quotes for safe FTS5 MATCH.

        Args:
            query: Raw search query

        Returns:
            Sanitised FTS5 query string
        """
        words = query.strip().split()
        if not words:
            return ''
        return ' '.join(f'"{w}"' for w in words)

    def _note_to_row(self, note: Note) -> tuple:
        """Convert a note to a database row tuple.

        Args:
            note: Note to convert

        Returns:
            Tuple of column values
        """
        summary = (
            note._cached_summary
            if note._cached_summary is not None
            else note.get_summary()
        )
        frequent_words_list = (
            note._cached_frequent_words
            if note._cached_frequent_words is not None
            else note.get_frequent_words()
        )

        return (
            note.ulid,
            note.date_key,
            note.friendly_name,
            note.title,
            ';'.join(note.tags) if note.tags else '',
            ';'.join(frequent_words_list),
            summary,
            note.content or '',
            note.file_path or '',
            note.created_at,
            note.updated_at,
            note.last_accessed,
            note.file_size,
            note.checksum,
            note.source_dir or '',
            note.source_repo or '',
            note.replaced_by or '',
        )

    def _row_to_note(self, row: sqlite3.Row) -> Note:
        """Convert a database row to a Note.

        Args:
            row: sqlite3.Row

        Returns:
            Note instance
        """
        note = Note(
            ulid=row['ulid'],
            date_key=row['date_key'],
            friendly_name=row['friendly_name'],
            title=row['title'],
            content='',  # Content not returned to callers
            tags=row['tags'].split(';') if row['tags'] else [],
            file_path=row['file_path'] if row['file_path'] else None,
            created_at=row['created_at'],
            updated_at=row['updated_at'],
            last_accessed=row['last_accessed'],
            file_size=int(row['file_size']) if row['file_size'] else None,
            checksum=row['checksum'] if row['checksum'] else None,
            replaced_by=row['replaced_by'] if row['replaced_by'] else None,
        )

        note._cached_summary = row['summary']
        note._cached_frequent_words = (
            row['frequent_words'].split(';') if row['frequent_words'] else []
        )
        note.source_dir = row['source_dir'] if row['source_dir'] else None
        note.source_repo = row['source_repo'] if row['source_repo'] else None

        return note

    def add_note(self, note: Note) -> None:
        """Add a note to the index.

        Args:
            note: Note to add
        """
        conn = self._get_connection()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO notes
                   (ulid, date_key, friendly_name, title, tags,
                    frequent_words, summary, content, file_path,
                    created_at, updated_at, last_accessed,
                    file_size, checksum, source_dir, source_repo, replaced_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                self._note_to_row(note),
            )
            conn.commit()
            logger.info(f"Added note {note.ulid} to index")
        finally:
            conn.close()

    def update_note(self, note: Note) -> None:
        """Update a note in the index.

        Args:
            note: Note to update
        """
        conn = self._get_connection()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO notes
                   (ulid, date_key, friendly_name, title, tags,
                    frequent_words, summary, content, file_path,
                    created_at, updated_at, last_accessed,
                    file_size, checksum, source_dir, source_repo, replaced_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                self._note_to_row(note),
            )
            conn.commit()
            logger.info(f"Updated note {note.ulid} in index")
        finally:
            conn.close()

    def remove_note(self, ulid: str) -> bool:
        """Remove a note from the index.

        Args:
            ulid: ULID of the note to remove

        Returns:
            True if note was removed, False if not found
        """
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "DELETE FROM notes WHERE ulid = ?", (ulid,)
            )
            conn.commit()
            if cursor.rowcount == 0:
                logger.warning(f"Note {ulid} not found in index")
                return False
            logger.info(f"Removed note {ulid} from index")
            return True
        finally:
            conn.close()

    def get_note(self, ulid: str) -> Optional[Note]:
        """Get a note from the index by ULID.

        Args:
            ulid: ULID of the note

        Returns:
            Note instance or None if not found
        """
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM notes WHERE ulid = ?", (ulid,)
            )
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_note(row)
        except Exception as e:
            logger.error(f"Error reading note {ulid}: {e}")
            return None
        finally:
            conn.close()

    def get_all_notes(self) -> List[Note]:
        """Get all notes from the index.

        Returns:
            List of all notes in the index
        """
        conn = self._get_connection()
        try:
            cursor = conn.execute("SELECT * FROM notes")
            notes = []
            for row in cursor:
                try:
                    notes.append(self._row_to_note(row))
                except Exception as e:
                    logger.warning(f"Error parsing row in index: {e}")
                    continue
            return notes
        except Exception as e:
            logger.error(f"Error reading index: {e}")
            return []
        finally:
            conn.close()

    def find_by_title(self, title: str, exact_match: bool = False) -> List[Note]:
        """Find notes by title.

        Args:
            title: Title to search for
            exact_match: If True, require exact match; if False, partial match

        Returns:
            List of matching notes
        """
        conn = self._get_connection()
        try:
            if exact_match:
                cursor = conn.execute(
                    "SELECT * FROM notes WHERE title = ? COLLATE NOCASE",
                    (title,),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM notes WHERE title LIKE ? COLLATE NOCASE",
                    (f"%{title}%",),
                )
            return [self._row_to_note(row) for row in cursor]
        finally:
            conn.close()

    def find_by_tags(self, tags: List[str], match_all: bool = False) -> List[Note]:
        """Find notes by tags.

        Args:
            tags: List of tags to search for
            match_all: If True, require all tags; if False, any tag

        Returns:
            List of matching notes
        """
        conn = self._get_connection()
        try:
            # Build LIKE clauses for each tag (case-insensitive)
            conditions = []
            params = []
            for tag in tags:
                tag_lower = tag.lower()
                # Match tag as whole segment between semicolons or at start/end
                conditions.append("LOWER(tags) LIKE ?")
                params.append(f"%{tag_lower}%")

            if match_all:
                where = " AND ".join(conditions)
            else:
                where = " OR ".join(conditions)

            cursor = conn.execute(
                f"SELECT * FROM notes WHERE {where}", params
            )
            rows = [self._row_to_note(row) for row in cursor]

            # Refine in Python for exact tag matching (LIKE is approximate)
            tags_lower = [t.lower() for t in tags]
            result = []
            for note in rows:
                note_tags_lower = [t.lower() for t in note.tags]
                if match_all:
                    if all(t in note_tags_lower for t in tags_lower):
                        result.append(note)
                else:
                    if any(t in note_tags_lower for t in tags_lower):
                        result.append(note)
            return result
        finally:
            conn.close()

    def find_by_date_range(self, start_date: str, end_date: str) -> List[Note]:
        """Find notes within a date range.

        Args:
            start_date: Start date in YYYYMMDD format
            end_date: End date in YYYYMMDD format

        Returns:
            List of matching notes
        """
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM notes "
                "WHERE substr(date_key, 1, 8) BETWEEN ? AND ?",
                (start_date, end_date),
            )
            return [self._row_to_note(row) for row in cursor]
        finally:
            conn.close()

    def search_text(self, query: str, search_fields: List[str] = None) -> List[Note]:
        """Search for text in notes.

        Args:
            query: Text to search for
            search_fields: Fields to search in (default: title, summary, frequent_words)

        Returns:
            List of matching notes
        """
        if search_fields is None:
            search_fields = ['title', 'summary', 'frequent_words']

        # Use FTS5 for supported fields
        fts_fields = {'title', 'content', 'tags', 'summary'}
        use_fts = any(f in fts_fields for f in search_fields)

        if use_fts:
            fts_query = self._sanitise_fts_query(query)
            if fts_query:
                conn = self._get_connection()
                try:
                    # Build column filter for FTS5
                    fts_cols = [f for f in search_fields if f in fts_fields]
                    if fts_cols:
                        col_filter = ' OR '.join(
                            f'{col} : {fts_query}' for col in fts_cols
                        )
                    else:
                        col_filter = fts_query

                    cursor = conn.execute(
                        "SELECT notes.* FROM notes "
                        "JOIN notes_fts ON notes.rowid = notes_fts.rowid "
                        "WHERE notes_fts MATCH ?",
                        (col_filter,),
                    )
                    return [self._row_to_note(row) for row in cursor]
                except Exception as e:
                    logger.warning(f"FTS5 search failed, falling back: {e}")
                finally:
                    conn.close()

        # Fallback: load all and filter in Python
        notes = self.get_all_notes()
        query_lower = query.lower()

        matching_notes = []
        for note in notes:
            for field_name in search_fields:
                if field_name == 'title':
                    field_value = note.title
                elif field_name == 'summary':
                    field_value = note.get_summary()
                elif field_name == 'frequent_words':
                    field_value = ';'.join(note.get_frequent_words())
                else:
                    field_value = getattr(note, field_name, '')

                if isinstance(field_value, list):
                    field_value = ';'.join(field_value)

                if query_lower in field_value.lower():
                    matching_notes.append(note)
                    break

        return matching_notes

    def search_text_ranked(
        self, query: str, limit: int = 50
    ) -> List[Tuple[Note, float]]:
        """FTS5 BM25 search with column weights.

        Column weights: title=10, content=1, tags=5, summary=3

        Args:
            query: Search query
            limit: Maximum results

        Returns:
            List of (Note, score) tuples sorted by relevance (best first)
        """
        fts_query = self._sanitise_fts_query(query)
        if not fts_query:
            return []

        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT notes.*, bm25(notes_fts, 10, 1, 5, 3) AS rank "
                "FROM notes "
                "JOIN notes_fts ON notes.rowid = notes_fts.rowid "
                "WHERE notes_fts MATCH ? "
                "ORDER BY rank "
                "LIMIT ?",
                (fts_query, limit),
            )
            results = []
            for row in cursor:
                note = self._row_to_note(row)
                # bm25() returns negative values; negate for positive score
                results.append((note, -row['rank']))
            return results
        except Exception as e:
            logger.warning(f"FTS5 ranked search failed: {e}")
            return []
        finally:
            conn.close()

    def list_notes(self, limit: int = 30, from_date: str = None) -> List[Note]:
        """List notes ordered by created date (newest first).

        Args:
            limit: Maximum number of notes to return
            from_date: ISO date string — only return notes created on or after this date

        Returns:
            List of notes ordered by created_at DESC
        """
        conn = self._get_connection()
        try:
            if from_date:
                cursor = conn.execute(
                    "SELECT * FROM notes WHERE created_at >= ? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (from_date, limit),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM notes ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            return [self._row_to_note(row) for row in cursor]
        finally:
            conn.close()

    def get_recent_notes(self, limit: int = 10) -> List[Note]:
        """Get the most recently updated notes.

        Args:
            limit: Maximum number of notes to return

        Returns:
            List of recent notes
        """
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM notes ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            )
            return [self._row_to_note(row) for row in cursor]
        finally:
            conn.close()

    def get_statistics(self) -> Dict[str, Any]:
        """Get index statistics.

        Returns:
            Dictionary with statistics
        """
        conn = self._get_connection()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt, "
                "COALESCE(SUM(file_size), 0) AS total_size, "
                "MIN(date_key) AS min_dk, "
                "MAX(date_key) AS max_dk "
                "FROM notes"
            ).fetchone()

            total_notes = row['cnt']
            if total_notes == 0:
                return {
                    'total_notes': 0,
                    'total_size': 0,
                    'unique_tags': 0,
                    'date_range': None,
                }

            # Count unique tags
            cursor = conn.execute("SELECT tags FROM notes WHERE tags != ''")
            all_tags = set()
            for tag_row in cursor:
                all_tags.update(tag_row['tags'].split(';'))

            min_date = row['min_dk'][:8] if row['min_dk'] else None
            max_date = row['max_dk'][:8] if row['max_dk'] else None

            return {
                'total_notes': total_notes,
                'total_size': row['total_size'],
                'unique_tags': len(all_tags),
                'date_range': (
                    f"{min_date} to {max_date}"
                    if min_date and max_date
                    else None
                ),
            }
        finally:
            conn.close()

    def rebuild_index(self, notes_dir: str = None) -> int:
        """Rebuild the entire index from markdown files.

        Args:
            notes_dir: Directory containing markdown files

        Returns:
            Number of notes indexed
        """
        if notes_dir is None:
            notes_dir = self.config.get_notes_directory()

        logger.info(f"Rebuilding index from {notes_dir}")

        # Clear existing data
        conn = self._get_connection()
        try:
            conn.execute("DELETE FROM notes")
            conn.commit()
        finally:
            conn.close()

        # Re-insert from .md files
        indexed_count = 0
        for file_path in Path(notes_dir).glob("*.md"):
            if file_path.name.startswith("."):
                continue

            try:
                note = Note.from_file(str(file_path))
                self.add_note(note)
                indexed_count += 1
            except Exception as e:
                logger.error(f"Error indexing file {file_path}: {e}")

        logger.info(f"Rebuilt index with {indexed_count} notes")
        return indexed_count

    def validate_index(self) -> Dict[str, Any]:
        """Validate the index for consistency.

        Returns:
            Dictionary with validation results
        """
        results = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'orphaned_files': [],
            'missing_files': [],
        }

        notes = self.get_all_notes()
        notes_dir = self.config.get_notes_directory()

        # Check for missing files
        for note in notes:
            if note.file_path and not os.path.exists(note.file_path):
                results['missing_files'].append(note.ulid)
                results['warnings'].append(
                    f"Missing file for note {note.ulid}: {note.file_path}"
                )

        # Check for orphaned files (files not in index)
        indexed_files = {note.file_path for note in notes if note.file_path}

        for file_path in Path(notes_dir).glob("*.md"):
            if file_path.name.startswith("."):
                continue

            full_path = str(file_path)
            if full_path not in indexed_files:
                results['orphaned_files'].append(full_path)
                results['warnings'].append(
                    f"Orphaned file not in index: {full_path}"
                )

        # Set validity
        if results['missing_files']:
            results['valid'] = False
            results['errors'].append(
                f"{len(results['missing_files'])} notes have missing files"
            )

        return results
