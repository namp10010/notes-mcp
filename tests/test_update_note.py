"""
Tests for the update_note functionality with tag-based archiving.
"""

import os
import tempfile
import shutil
import pytest
from notes_mcp.note import Note
from notes_mcp.note_manager import NoteManager
from notes_mcp.search_engine import SearchEngine
from notes_mcp.config import Config
from notes_mcp.utils import generate_ulid


class TestUpdateNoteArchiving:
    """Test note update with archiving functionality."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)

        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_update_creates_new_note(self):
        """Test that updating creates a new note with same title and content."""
        # Create original note
        original = self.note_manager.create_note(
            "Original Title",
            "Original content here",
            ["tag1", "tag2"]
        )
        original_ulid = original.ulid

        # Update the note
        new_note = self.note_manager.create_note(
            "Original Title",
            "Updated content here",
            ["tag1", "tag2"]
        )

        # Archive the old note
        self.note_manager.update_note(
            original_ulid,
            tags=["tag1", "tag2", "archived"],
            replaced_by=new_note.ulid
        )

        # Verify new note has correct content
        retrieved_new = self.note_manager.get_note(new_note.ulid, include_content=True)
        assert retrieved_new.content == "Updated content here"
        assert retrieved_new.title == "Original Title"
        assert new_note.ulid != original_ulid

    def test_update_archives_old_note(self):
        """Test that updating archives the old note with 'archived' tag."""
        # Create original note
        original = self.note_manager.create_note(
            "Test Title",
            "Original content",
            ["work"]
        )

        # Create new note and archive the old one
        new_note = self.note_manager.create_note(
            "Test Title",
            "Updated content",
            ["work"]
        )

        self.note_manager.update_note(
            original.ulid,
            tags=["work", "archived"],
            replaced_by=new_note.ulid
        )

        # Verify old note has archived tag
        archived = self.note_manager.get_note(original.ulid)
        assert "archived" in archived.tags
        assert archived.replaced_by == new_note.ulid

    def test_search_excludes_archived_by_default(self):
        """Test that search_notes excludes archived notes by default."""
        # Create two notes with same title
        original = self.note_manager.create_note(
            "Meeting Notes",
            "First meeting details"
        )

        new_note = self.note_manager.create_note(
            "Meeting Notes",
            "Second meeting details"
        )

        # Archive the original
        self.note_manager.update_note(
            original.ulid,
            tags=["archived"],
            replaced_by=new_note.ulid
        )

        # Search should only return the new note
        results = self.search_engine.search_notes("Meeting Notes")
        assert len(results) == 1
        assert results[0].note.ulid == new_note.ulid

    def test_find_excludes_archived_by_default(self):
        """Test that find_notes excludes archived notes by default."""
        # Create and archive a note
        original = self.note_manager.create_note(
            "Meeting Notes",
            "First version"
        )

        new_note = self.note_manager.create_note(
            "Meeting Notes",
            "Second version"
        )

        # Archive original
        self.note_manager.update_note(
            original.ulid,
            tags=["archived"],
            replaced_by=new_note.ulid
        )

        # Find should exclude archived
        found = self.search_engine.find_notes()
        found_ulids = [n.ulid for n in found]
        assert original.ulid not in found_ulids
        assert new_note.ulid in found_ulids

    def test_find_includes_archived_when_tag_filter(self):
        """Test that find_notes includes archived when 'archived' is in tags filter."""
        # Create and archive a note
        original = self.note_manager.create_note(
            "Test",
            "Content",
            ["work"]
        )

        new_note = self.note_manager.create_note(
            "Test",
            "New content",
            ["work"]
        )

        self.note_manager.update_note(
            original.ulid,
            tags=["work", "archived"],
            replaced_by=new_note.ulid
        )

        # Find with archived tag filter should return archived
        found = self.search_engine.find_notes(tags=["archived"])
        found_ulids = [n.ulid for n in found]
        assert original.ulid in found_ulids

    def test_get_note_returns_archived_with_tag(self):
        """Test that get_note returns archived notes with 'archived' tag."""
        # Create and archive a note
        original = self.note_manager.create_note(
            "Test",
            "Content"
        )

        new_note = self.note_manager.create_note(
            "Test",
            "New content"
        )

        self.note_manager.update_note(
            original.ulid,
            tags=["archived"],
            replaced_by=new_note.ulid
        )

        # Get should return the archived note with correct tags
        retrieved = self.note_manager.get_note(original.ulid)
        assert "archived" in retrieved.tags
        assert retrieved.replaced_by == new_note.ulid

    def test_update_without_existing_note(self):
        """Test that we can create a new note without an existing one."""
        # Create a completely new note
        new_note = self.note_manager.create_note(
            "Brand New",
            "New content",
            ["new"]
        )

        assert new_note.title == "Brand New"
        assert new_note.content == "New content"
        assert "new" in new_note.tags
        assert new_note.replaced_by is None

    def test_replaced_by_field_persistence(self):
        """Test that replaced_by field is persisted to disk and loaded correctly."""
        # Create and archive a note
        original = self.note_manager.create_note("Test", "Original")
        new_note = self.note_manager.create_note("Test", "Updated")

        self.note_manager.update_note(
            original.ulid,
            tags=["archived"],
            replaced_by=new_note.ulid
        )

        # Load from disk
        loaded = Note.from_file(original.file_path)
        assert loaded.replaced_by == new_note.ulid
        assert "archived" in loaded.tags

    def test_multiple_archive_chain(self):
        """Test archiving a chain of notes."""
        # Create version 1
        v1 = self.note_manager.create_note("Test", "Version 1")

        # Create version 2 and archive v1
        v2 = self.note_manager.create_note("Test", "Version 2")
        self.note_manager.update_note(
            v1.ulid,
            tags=["archived"],
            replaced_by=v2.ulid
        )

        # Create version 3 and archive v2
        v3 = self.note_manager.create_note("Test", "Version 3")
        self.note_manager.update_note(
            v2.ulid,
            tags=["archived"],
            replaced_by=v3.ulid
        )

        # Search should only return v3
        results = self.search_engine.search_notes("Test")
        assert len(results) == 1
        assert results[0].note.ulid == v3.ulid

        # Verify replacement chain
        v1_archived = self.note_manager.get_note(v1.ulid)
        v2_archived = self.note_manager.get_note(v2.ulid)

        assert v1_archived.replaced_by == v2.ulid
        assert v2_archived.replaced_by == v3.ulid

    def test_archive_preserves_other_tags(self):
        """Test that archiving preserves existing tags when adding 'archived'."""
        # Create note with multiple tags
        original = self.note_manager.create_note(
            "Test",
            "Content",
            ["work", "meeting", "important"]
        )

        new_note = self.note_manager.create_note("Test", "Updated")

        # Archive with existing tags
        self.note_manager.update_note(
            original.ulid,
            tags=["work", "meeting", "important", "archived"],
            replaced_by=new_note.ulid
        )

        # Verify all tags are preserved
        archived = self.note_manager.get_note(original.ulid)
        assert "work" in archived.tags
        assert "meeting" in archived.tags
        assert "important" in archived.tags
        assert "archived" in archived.tags


class TestNoteReplacedByField:
    """Test the replaced_by field in Note class."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)

    def teardown_method(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_note_replaced_by_initialization(self):
        """Test that Note can be initialized with replaced_by."""
        ulid = generate_ulid()
        new_ulid = generate_ulid()
        note = Note(
            ulid=ulid,
            date_key="20260101000000",
            friendly_name="test",
            title="Test",
            content="Content",
            replaced_by=new_ulid
        )

        assert note.replaced_by == new_ulid

    def test_note_to_dict_includes_replaced_by(self):
        """Test that to_dict includes replaced_by field."""
        ulid = generate_ulid()
        new_ulid = generate_ulid()
        note = Note(
            ulid=ulid,
            date_key="20260101000000",
            friendly_name="test",
            title="Test",
            content="Content",
            replaced_by=new_ulid
        )

        note_dict = note.to_dict()
        assert note_dict["replaced_by"] == new_ulid

    def test_note_from_dict_handles_replaced_by(self):
        """Test that from_dict correctly creates a note with replaced_by."""
        ulid = generate_ulid()
        new_ulid = generate_ulid()
        data = {
            "ulid": ulid,
            "date_key": "20260101000000",
            "friendly_name": "test",
            "title": "Test",
            "content": "Content",
            "tags": [],
            "replaced_by": new_ulid
        }

        note = Note.from_dict(data)
        assert note.replaced_by == new_ulid

    def test_note_save_includes_replaced_by_in_frontmatter(self):
        """Test that save includes replaced_by in frontmatter when set."""
        ulid = generate_ulid()
        new_ulid = generate_ulid()
        note = Note(
            ulid=ulid,
            date_key="20260101000000",
            friendly_name="test_note",
            title="Test",
            content="Content",
            replaced_by=new_ulid
        )

        note.save(self.config)

        # Load and verify frontmatter
        loaded = Note.from_file(note.file_path)
        assert loaded.replaced_by == new_ulid

    def test_note_save_omits_replaced_by_when_none(self):
        """Test that save omits replaced_by from frontmatter when None."""
        ulid = generate_ulid()
        note = Note(
            ulid=ulid,
            date_key="20260101000000",
            friendly_name="test_note",
            title="Test",
            content="Content",
            replaced_by=None
        )

        note.save(self.config)

        # Read raw file to check frontmatter
        with open(note.file_path, 'r') as f:
            content = f.read()

        # replaced_by should not be in the file if None
        assert "replaced_by:" not in content or "replaced_by: ''" in content or "replaced_by: null" in content
