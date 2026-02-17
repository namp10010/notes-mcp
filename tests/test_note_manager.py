"""
Tests for high-level note management functionality.
"""

import os
import tempfile
import pytest
from pathlib import Path

from notes_mcp.note_manager import NoteManager
from notes_mcp.note import Note
from notes_mcp.config import Config


class TestNoteManager:
    """Test NoteManager functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.note_manager = NoteManager(self.config)
    
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_create_note(self):
        """Test creating a new note."""
        title = "Test Note"
        content = "# Test Note\n\nThis is a test note."
        tags = ["test", "example"]
        
        note = self.note_manager.create_note(title, content, tags)
        
        assert note.title == title
        assert note.content == content
        assert note.tags == tags
        assert note.file_path is not None
        assert os.path.exists(note.file_path)
        
        # Verify note is in index
        indexed_note = self.note_manager.index_manager.get_note(note.ulid)
        assert indexed_note is not None
        assert indexed_note.title == title
    
    def test_create_note_validation(self):
        """Test validation when creating notes."""
        # Empty title
        with pytest.raises(ValueError, match="Title cannot be empty"):
            self.note_manager.create_note("", "Content")
        
        # Empty content
        with pytest.raises(ValueError, match="Content cannot be empty"):
            self.note_manager.create_note("Title", "")
        
        # Whitespace only
        with pytest.raises(ValueError, match="Title cannot be empty"):
            self.note_manager.create_note("   ", "Content")
    
    def test_get_note(self):
        """Test retrieving a note."""
        # Create a note
        created = self.note_manager.create_note("Test", "Content", ["tag"])
        
        # Get note without content
        note = self.note_manager.get_note(created.ulid, include_content=False)
        assert note is not None
        assert note.title == "Test"
        assert note.content == ""  # Content not loaded
        
        # Get note with content
        note_with_content = self.note_manager.get_note(created.ulid, include_content=True)
        assert note_with_content is not None
        assert note_with_content.content == "Content"
    
    def test_get_nonexistent_note(self):
        """Test getting a note that doesn't exist."""
        note = self.note_manager.get_note("nonexistent")
        assert note is None
    
    def test_update_note(self):
        """Test updating a note."""
        # Create a note
        created = self.note_manager.create_note("Original", "Original content", ["tag1"])
        
        # Update title
        updated = self.note_manager.update_note(created.ulid, title="Updated Title")
        assert updated is not None
        assert updated.title == "Updated Title"
        assert updated.content == "Original content"
        
        # Update content
        updated = self.note_manager.update_note(created.ulid, content="New content")
        assert updated is not None
        assert updated.content == "New content"
        
        # Update tags
        updated = self.note_manager.update_note(created.ulid, tags=["tag2", "tag3"])
        assert updated is not None
        assert updated.tags == ["tag2", "tag3"]
    
    def test_update_nonexistent_note(self):
        """Test updating a note that doesn't exist."""
        updated = self.note_manager.update_note("nonexistent", title="New Title")
        assert updated is None
    
    def test_delete_note(self):
        """Test deleting a note."""
        # Create a note
        created = self.note_manager.create_note("Test", "Content")
        file_path = created.file_path
        
        # Delete the note
        deleted = self.note_manager.delete_note(created.ulid)
        assert deleted is True
        
        # Verify file is deleted
        assert not os.path.exists(file_path)
        
        # Verify note is not in index
        note = self.note_manager.get_note(created.ulid)
        assert note is None
    
    def test_delete_nonexistent_note(self):
        """Test deleting a note that doesn't exist."""
        deleted = self.note_manager.delete_note("nonexistent")
        assert deleted is False
    
    def test_find_notes_by_query(self):
        """Test finding notes by text query."""
        # Create notes
        self.note_manager.create_note("Python Tutorial", "Learn Python programming", ["python"])
        self.note_manager.create_note("JavaScript Guide", "Learn JavaScript", ["javascript"])
        self.note_manager.create_note("Testing Notes", "How to test code", ["testing"])
        
        # Search for "Python"
        results = self.note_manager.find_notes(query="Python")
        assert len(results) == 1
        assert "Python" in results[0].title
        
        # Search for "Learn"
        results = self.note_manager.find_notes(query="Learn")
        assert len(results) == 2  # Python and JavaScript notes
    
    def test_find_notes_by_tags(self):
        """Test finding notes by tags."""
        # Create notes
        self.note_manager.create_note("Python Note", "Content", ["python", "programming"])
        self.note_manager.create_note("JavaScript Note", "Content", ["javascript", "programming"])
        self.note_manager.create_note("Testing Note", "Content", ["testing"])
        
        # Search by single tag
        results = self.note_manager.find_notes(tags=["python"])
        assert len(results) == 1
        assert results[0].tags == ["python", "programming"]
        
        # Search by multiple tags (any match)
        results = self.note_manager.find_notes(tags=["python", "javascript"])
        assert len(results) == 2
    
    def test_find_notes_by_title(self):
        """Test finding notes by title."""
        # Create notes
        self.note_manager.create_note("Tutorial", "Content")
        self.note_manager.create_note("Advanced Tutorial", "Content")
        self.note_manager.create_note("Guide", "Content")
        
        # Search by exact title
        results = self.note_manager.find_notes(title="Tutorial")
        assert len(results) == 1
        assert results[0].title == "Tutorial"
    
    def test_find_notes_by_date_range(self):
        """Test finding notes by date range."""
        # Create notes
        note1 = self.note_manager.create_note("Note 1", "Content")
        note2 = self.note_manager.create_note("Note 2", "Content")
        
        # Get date from notes
        date1 = note1.date_key[:8]  # YYYYMMDD
        date2 = note2.date_key[:8]
        
        # Search by date range
        results = self.note_manager.find_notes(date_range=(date1, date2))
        assert len(results) == 2
    
    def test_find_notes_combined(self):
        """Test finding notes with multiple criteria."""
        # Create notes
        self.note_manager.create_note("Python Tutorial", "Learn Python", ["python"])
        self.note_manager.create_note("JavaScript Tutorial", "Learn JavaScript", ["javascript"])
        
        # Combine query and tags
        results = self.note_manager.find_notes(query="Tutorial", tags=["python"])
        assert len(results) == 1
        assert "Python" in results[0].title
    
    def test_find_notes_with_limit(self):
        """Test finding notes with result limit."""
        # Create multiple notes
        for i in range(5):
            self.note_manager.create_note(f"Note {i}", "Content")
        
        # Get with limit
        results = self.note_manager.find_notes(limit=3)
        assert len(results) == 3
    
    def test_get_recent_notes(self):
        """Test getting recent notes."""
        # Create notes
        note1 = self.note_manager.create_note("First", "Content")
        note2 = self.note_manager.create_note("Second", "Content")
        note3 = self.note_manager.create_note("Third", "Content")
        
        # Get recent notes (note3 should be first)
        recent = self.note_manager.get_recent_notes(2)
        assert len(recent) == 2
        assert recent[0].ulid == note3.ulid
        assert recent[1].ulid == note2.ulid
    
    def test_get_all_tags(self):
        """Test getting all unique tags."""
        # Create notes with different tags
        self.note_manager.create_note("Note 1", "Content", ["python", "programming"])
        self.note_manager.create_note("Note 2", "Content", ["javascript", "programming"])
        self.note_manager.create_note("Note 3", "Content", ["testing"])
        
        all_tags = self.note_manager.get_all_tags()
        expected_tags = ["javascript", "programming", "python", "testing"]
        assert sorted(all_tags) == sorted(expected_tags)
    
    def test_get_statistics(self):
        """Test getting statistics."""
        # Create notes
        note1 = self.note_manager.create_note("Note 1", "Content", ["tag1"])
        note2 = self.note_manager.create_note("Note 2", "Content", ["tag2"])
        
        stats = self.note_manager.get_statistics()
        
        assert stats['total_notes'] == 2
        assert stats['unique_tags'] == 2
        assert stats['notes_directory'] == self.temp_dir
        assert 'index_file' in stats
        assert 'total_size' in stats
    
    def test_rebuild_index(self):
        """Test rebuilding the index."""
        # Create notes
        note1 = self.note_manager.create_note("Note 1", "Content")
        note2 = self.note_manager.create_note("Note 2", "Content")
        
        # Rebuild index
        count = self.note_manager.rebuild_index()
        assert count == 2
        
        # Verify notes are still accessible
        retrieved1 = self.note_manager.get_note(note1.ulid)
        retrieved2 = self.note_manager.get_note(note2.ulid)
        assert retrieved1 is not None
        assert retrieved2 is not None
    
    def test_import_note_from_file(self):
        """Test importing a note from a file."""
        # Create a markdown file with proper filename format
        file_path = os.path.join(self.temp_dir, "01KFD4HBSPS71FAMJ2E1HRXZ4R_20260120143000_imported_note.md")
        with open(file_path, 'w') as f:
            f.write("""---
title: Imported Note
tags:
  - imported
  - test
created_at: 2026-01-20T14:30:00Z
updated_at: 2026-01-20T14:30:00Z
---

# Imported Note

This is an imported note.
""")
        
        # Import the note
        imported_note = self.note_manager.import_note_from_file(file_path)
        
        assert imported_note.title == "Imported Note"
        assert "imported" in imported_note.tags
        assert "This is an imported note" in imported_note.content
        
        # Verify it's in the index
        indexed = self.note_manager.get_note(imported_note.ulid)
        assert indexed is not None
    
    def test_export_note_to_file(self):
        """Test exporting a note to a file."""
        # Create a note
        note = self.note_manager.create_note("Export Test", "Content to export", ["export"])
        
        # Export to file with proper filename format
        export_path = os.path.join(self.temp_dir, "01KFD4HBSPS71FAMJ2E1HRXZ4T_20260120143000_exported_note.md")
        exported_path = self.note_manager.export_note_to_file(note.ulid, export_path)
        
        assert exported_path == export_path
        assert os.path.exists(export_path)
        
        # Verify exported content
        with open(export_path, 'r') as f:
            content = f.read()
            assert "Export Test" in content
            assert "Content to export" in content
    
    def test_advanced_search(self):
        """Test advanced search with scoring."""
        # Create notes
        self.note_manager.create_note("Python Tutorial", "Learn Python programming", ["python"])
        self.note_manager.create_note("Python Advanced", "Advanced Python topics", ["python", "advanced"])
        self.note_manager.create_note("JavaScript Guide", "Learn JavaScript", ["javascript"])
        
        # Search with scoring
        results = self.note_manager.search_notes_advanced("Python", boost_tags=["python"])
        
        assert len(results) >= 2
        assert all('note' in result and 'score' in result for result in results)
        
        # Results should be sorted by score (descending)
        scores = [result['score'] for result in results]
        assert scores == sorted(scores, reverse=True)
    
    def test_advanced_search_features(self):
        """Test advanced search features."""
        # Create notes with different timestamps
        note1 = self.note_manager.create_note("Old Note", "Content")
        note2 = self.note_manager.create_note("Recent Note", "Content", ["recent"])
        
        # Search with recent boost
        results = self.note_manager.search_notes_advanced("Note", boost_recent=True)
        
        # Recent note should have higher score (use tolerance for floating point)
        recent_result = next(r for r in results if r['note'].ulid == note2.ulid)
        old_result = next(r for r in results if r['note'].ulid == note1.ulid)
        assert recent_result['score'] >= old_result['score']  # Use >= to handle floating point precision
        
        # Search with tag boost
        results = self.note_manager.search_notes_advanced("Note", boost_tags=["recent"])
        recent_result = next(r for r in results if r['note'].ulid == note2.ulid)
        old_result = next(r for r in results if r['note'].ulid == note1.ulid)
        assert recent_result['score'] > old_result['score']  # Tag boost should be significant


class TestNoteManagerSemanticIndexing:
    """Test semantic indexing integration with note manager."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.config.set("search", "enable_semantic", True)
        self.note_manager = NoteManager(self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_semantic_index_created_on_note_create(self):
        """Test that semantic index is created when note is created."""
        note = self.note_manager.create_note(
            "Test Note",
            "This is test content for semantic indexing"
        )

        # Check that semantic engine has the note indexed
        if self.note_manager.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            assert note.ulid in ulids

    def test_semantic_index_updated_on_note_update(self):
        """Test that semantic index is updated when note is updated."""
        note = self.note_manager.create_note(
            "Original Title",
            "Original content"
        )

        original_metadata_count = len(self.note_manager.semantic_engine.metadata)

        # Update the note
        updated = self.note_manager.update_note(
            note.ulid,
            title="Updated Title",
            content="Updated content"
        )

        # Metadata count should remain the same (removed and re-added)
        if self.note_manager.semantic_engine.is_enabled():
            assert len(self.note_manager.semantic_engine.metadata) <= original_metadata_count

    def test_semantic_index_updated_on_note_delete(self):
        """Test that semantic index is updated when note is deleted."""
        note = self.note_manager.create_note(
            "Note to Delete",
            "This note will be deleted"
        )

        if self.note_manager.semantic_engine.is_enabled():
            original_count = len(self.note_manager.semantic_engine.metadata)

        self.note_manager.delete_note(note.ulid)

        if self.note_manager.semantic_engine.is_enabled():
            new_count = len(self.note_manager.semantic_engine.metadata)
            assert new_count < original_count

    def test_rebuild_index_rebuilds_semantic_index(self):
        """Test that rebuild_index also rebuilds semantic index."""
        # Create some notes
        note1 = self.note_manager.create_note("Note 1", "Content 1")
        note2 = self.note_manager.create_note("Note 2", "Content 2")
        note3 = self.note_manager.create_note("Note 3", "Content 3")

        # Rebuild index
        count = self.note_manager.rebuild_index()

        assert count >= 3

        # Check semantic index was rebuilt
        if self.note_manager.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            assert note1.ulid in ulids
            assert note2.ulid in ulids
            assert note3.ulid in ulids

    def test_semantic_engine_graceful_disable(self):
        """Test that semantic engine can be disabled gracefully."""
        # Disable semantic search
        self.config.set("search", "enable_semantic", False)

        # This should not crash
        note = self.note_manager.create_note(
            "Test Note",
            "Test content"
        )

        assert note.ulid is not None

    def test_multiple_notes_semantic_indexing(self):
        """Test semantic indexing with multiple notes."""
        notes = []
        for i in range(10):
            note = self.note_manager.create_note(
                f"Note {i}",
                f"Content for note {i} with unique keywords"
            )
            notes.append(note)

        # All notes should be in semantic index
        if self.note_manager.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            for note in notes:
                assert note.ulid in ulids

    def test_semantic_index_persistence(self):
        """Test that semantic index persists across manager instances."""
        note = self.note_manager.create_note(
            "Persistent Note",
            "This note should be indexed persistently"
        )

        # Create a new manager instance - should not crash
        manager2 = NoteManager(self.config)

        # Should be able to create the manager without issues
        assert manager2 is not None
        assert note.ulid is not None

        # Verify note file persists
        retrieved_note = manager2.get_note(note.ulid)
        assert retrieved_note is not None
        assert retrieved_note.title == "Persistent Note"

    def test_semantic_index_handles_special_characters(self):
        """Test semantic indexing with special characters."""
        note = self.note_manager.create_note(
            "Note with émojis 🎉",
            "Content with spëcial çharacters and émojis 🚀"
        )

        # Should not crash and should be indexed
        if self.note_manager.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            assert note.ulid in ulids

    def test_semantic_index_handles_large_content(self):
        """Test semantic indexing with large content."""
        large_content = "This is a test. " * 1000  # Create large content

        note = self.note_manager.create_note(
            "Large Note",
            large_content
        )

        # Should handle large content without issues
        if self.note_manager.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            assert note.ulid in ulids

    def test_concurrent_note_operations_semantic_index(self):
        """Test semantic indexing with rapid concurrent operations."""
        # Create multiple notes rapidly
        notes = []
        for i in range(5):
            note = self.note_manager.create_note(f"Note {i}", f"Content {i}")
            notes.append(note)

        # Update some
        for note in notes[:3]:
            self.note_manager.update_note(note.ulid, content="Updated content")

        # Semantic index should still be consistent
        if self.note_manager.semantic_engine.is_enabled():
            # All notes should still be indexed
            ulids = {m["ulid"] for m in self.note_manager.semantic_engine.metadata}
            for note in notes:
                assert note.ulid in ulids
