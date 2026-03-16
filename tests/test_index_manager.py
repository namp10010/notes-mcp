"""
Tests for index management functionality.
"""

import os
import tempfile
import sqlite3
import pytest
from pathlib import Path

from notes_mcp.index_manager import IndexManager
from notes_mcp.note import Note
from notes_mcp.config import Config


class TestIndexManager:
    """Test IndexManager functionality."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.index_manager = IndexManager(self.config)

        # Create test notes
        self.note1 = Note(
            ulid="01KFD4HBSPS71FAMJ2E1HRXZ4R",
            date_key="20260120143000",
            friendly_name="test_note",
            title="Test Note",
            content="# Test Note\n\nThis is a test note.",
            tags=["test", "example"],
            file_path=os.path.join(self.temp_dir, "01KFD4HBSPS71FAMJ2E1HRXZ4R_20260120143000_test_note.md"),
            created_at="2026-01-20T14:30:00Z",
            updated_at="2026-01-20T14:30:00Z",
            last_accessed="2026-01-20T14:30:00Z",
            file_size=100,
            checksum="abc123"
        )

        self.note2 = Note(
            ulid="01KFD4HBSPS71FAMJ2E1HRXZ4S",
            date_key="20260120143100",
            friendly_name="another_note",
            title="Another Note",
            content="# Another Note\n\nThis is another note.",
            tags=["example", "different"],
            file_path=os.path.join(self.temp_dir, "01KFD4HBSPS71FAMJ2E1HRXZ4S_20260120143100_another_note.md"),
            created_at="2026-01-20T14:31:00Z",
            updated_at="2026-01-20T14:31:00Z",
            last_accessed="2026-01-20T14:31:00Z",
            file_size=150,
            checksum="def456"
        )

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_index_file_creation(self):
        """Test index file is created in correct location."""
        expected_path = os.path.join(self.temp_dir, ".notes_index.db")
        assert self.index_manager.index_file == expected_path

    def test_add_note(self):
        """Test adding a note to the index."""
        self.index_manager.add_note(self.note1)

        # Verify note was added
        retrieved = self.index_manager.get_note(self.note1.ulid)
        assert retrieved is not None
        assert retrieved.ulid == self.note1.ulid
        assert retrieved.title == self.note1.title
        assert retrieved.tags == self.note1.tags

    def test_add_duplicate_note(self):
        """Test adding a note that already exists."""
        self.index_manager.add_note(self.note1)

        # Add the same note again (should update)
        self.index_manager.add_note(self.note1)

        # Should still only have one note
        all_notes = self.index_manager.get_all_notes()
        assert len(all_notes) == 1

    def test_update_note(self):
        """Test updating a note in the index."""
        self.index_manager.add_note(self.note1)

        # Update the note
        self.note1.title = "Updated Title"
        self.note1.tags.append("updated")
        self.index_manager.update_note(self.note1)

        # Verify update
        retrieved = self.index_manager.get_note(self.note1.ulid)
        assert retrieved.title == "Updated Title"
        assert "updated" in retrieved.tags

    def test_remove_note(self):
        """Test removing a note from the index."""
        self.index_manager.add_note(self.note1)

        # Remove the note
        removed = self.index_manager.remove_note(self.note1.ulid)
        assert removed is True

        # Verify removal
        retrieved = self.index_manager.get_note(self.note1.ulid)
        assert retrieved is None

    def test_remove_nonexistent_note(self):
        """Test removing a note that doesn't exist."""
        removed = self.index_manager.remove_note("nonexistent")
        assert removed is False

    def test_get_all_notes(self):
        """Test getting all notes from index."""
        # Add multiple notes
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        all_notes = self.index_manager.get_all_notes()
        assert len(all_notes) == 2

        ulids = [note.ulid for note in all_notes]
        assert self.note1.ulid in ulids
        assert self.note2.ulid in ulids

    def test_find_by_title_exact(self):
        """Test finding notes by exact title match."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        results = self.index_manager.find_by_title("Test Note", exact_match=True)
        assert len(results) == 1
        assert results[0].ulid == self.note1.ulid

    def test_find_by_title_partial(self):
        """Test finding notes by partial title match."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        results = self.index_manager.find_by_title("Note", exact_match=False)
        assert len(results) == 2  # Both notes contain "Note"

    def test_find_by_tags_any(self):
        """Test finding notes by any tag match."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        results = self.index_manager.find_by_tags(["test"], match_all=False)
        assert len(results) == 1
        assert results[0].ulid == self.note1.ulid

        results = self.index_manager.find_by_tags(["example"], match_all=False)
        assert len(results) == 2  # Both notes have "example"

    def test_find_by_tags_all(self):
        """Test finding notes by all tags match."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        results = self.index_manager.find_by_tags(["test", "example"], match_all=True)
        assert len(results) == 1
        assert results[0].ulid == self.note1.ulid

        results = self.index_manager.find_by_tags(["test", "different"], match_all=True)
        assert len(results) == 0  # No note has both tags

    def test_find_by_date_range(self):
        """Test finding notes by date range."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        # Same day range
        results = self.index_manager.find_by_date_range("20260120", "20260120")
        assert len(results) == 2

        # Narrow range
        results = self.index_manager.find_by_date_range("20260120", "20260120")
        assert len(results) == 2

        # Different day
        results = self.index_manager.find_by_date_range("20260121", "20260121")
        assert len(results) == 0

    def test_search_text(self):
        """Test text search functionality."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        # Search in title
        results = self.index_manager.search_text("Test")
        assert len(results) == 1
        assert results[0].ulid == self.note1.ulid

        # Search in summary (should find both since both have "note" in title)
        results = self.index_manager.search_text("note")
        assert len(results) >= 1

    def test_get_recent_notes(self):
        """Test getting recent notes."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        # note2 is more recent
        recent = self.index_manager.get_recent_notes(1)
        assert len(recent) == 1
        assert recent[0].ulid == self.note2.ulid

    def test_get_statistics(self):
        """Test getting index statistics."""
        self.index_manager.add_note(self.note1)
        self.index_manager.add_note(self.note2)

        stats = self.index_manager.get_statistics()

        assert stats['total_notes'] == 2
        assert stats['total_size'] == 250  # 100 + 150
        assert stats['unique_tags'] == 3  # test, example, different
        assert '20260120' in stats['date_range']

    def test_rebuild_index(self):
        """Test rebuilding index from files."""
        # Create some markdown files
        for note in [self.note1, self.note2]:
            with open(note.file_path, 'w') as f:
                f.write(f"# {note.title}\n\n{note.content}")

        # Rebuild index
        count = self.index_manager.rebuild_index()
        assert count == 2

        # Verify notes are in index
        retrieved1 = self.index_manager.get_note(self.note1.ulid)
        retrieved2 = self.index_manager.get_note(self.note2.ulid)
        assert retrieved1 is not None
        assert retrieved2 is not None

    def test_validate_index(self):
        """Test index validation."""
        # Add note to index
        self.index_manager.add_note(self.note1)

        # Create the actual file
        with open(self.note1.file_path, 'w') as f:
            f.write(f"# {self.note1.title}\n\n{self.note1.content}")

        # Validate
        results = self.index_manager.validate_index()
        assert results['valid'] is True
        assert len(results['errors']) == 0

        # Remove the file and validate again
        os.remove(self.note1.file_path)
        results = self.index_manager.validate_index()
        assert results['valid'] is False
        assert len(results['missing_files']) > 0

    def test_db_schema(self):
        """Test SQLite database schema and FTS5 table."""
        self.index_manager.add_note(self.note1)

        # Open database directly
        conn = sqlite3.connect(self.index_manager.index_file)
        conn.row_factory = sqlite3.Row

        # Check notes table columns
        cursor = conn.execute("PRAGMA table_info(notes)")
        columns = [row['name'] for row in cursor]
        expected_columns = [
            'ulid', 'date_key', 'friendly_name', 'title', 'tags',
            'frequent_words', 'summary', 'content', 'file_path',
            'created_at', 'updated_at', 'last_accessed', 'file_size', 'checksum',
            'source_dir', 'source_repo', 'replaced_by'
        ]
        assert columns == expected_columns

        # Check FTS5 virtual table exists
        cursor = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name='notes_fts'"
        )
        assert cursor.fetchone() is not None

        # Check row data
        cursor = conn.execute("SELECT * FROM notes WHERE ulid = ?", (self.note1.ulid,))
        row = cursor.fetchone()
        assert row['ulid'] == self.note1.ulid
        assert row['title'] == self.note1.title
        assert row['tags'] == ';'.join(self.note1.tags)

        conn.close()

    def test_empty_index(self):
        """Test operations on empty index."""
        # Get note from empty index
        note = self.index_manager.get_note("nonexistent")
        assert note is None

        # Get all notes from empty index
        all_notes = self.index_manager.get_all_notes()
        assert len(all_notes) == 0

        # Search empty index
        results = self.index_manager.search_text("query")
        assert len(results) == 0

        # Statistics for empty index
        stats = self.index_manager.get_statistics()
        assert stats['total_notes'] == 0
        assert stats['total_size'] == 0
        assert stats['unique_tags'] == 0
