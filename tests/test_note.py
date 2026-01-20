"""
Tests for note management functionality.
"""

import os
import tempfile
import pytest
from datetime import datetime
from pathlib import Path

from notes_mcp.note import Note
from notes_mcp.config import Config


class TestNote:
    """Test Note class functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
    
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_note_creation(self):
        """Test creating a note from content."""
        title = "Test Note"
        content = "# Test Note\n\nThis is a test note."
        tags = ["test", "example"]
        
        note = Note.from_content(title, content, tags, self.config)
        
        assert note.title == title
        assert note.content == content
        assert note.tags == tags
        assert note.ulid is not None
        assert len(note.ulid) == 26  # ULID length
        assert note.date_key is not None
        assert len(note.date_key) == 14  # YYYYMMDDHHmmss
        assert note.friendly_name == "test_note"
    
    def test_note_filename_generation(self):
        """Test filename generation."""
        note = Note.from_content("Test Note", "Content", [], self.config)
        filename = note.get_filename()
        
        # Check format: <ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md
        assert filename.endswith('.md')
        parts = filename[:-3].split('_', 2)  # Split into max 3 parts
        assert len(parts) == 3
        assert parts[0] == note.ulid
        assert parts[1] == note.date_key
        assert parts[2] == note.friendly_name
    
    def test_note_save_and_load(self):
        """Test saving and loading a note."""
        title = "Test Note"
        content = "# Test Note\n\nThis is test content."
        tags = ["test", "markdown"]
        
        # Create and save note
        note = Note.from_content(title, content, tags, self.config)
        file_path = note.save(self.config)
        
        assert os.path.exists(file_path)
        assert file_path == note.get_full_path(self.config)
        
        # Load note from file
        loaded_note = Note.from_file(file_path)
        
        assert loaded_note.ulid == note.ulid
        assert loaded_note.title == title
        assert loaded_note.content == content
        assert loaded_note.tags == tags
        assert loaded_note.file_path == file_path
    
    def test_note_update_content(self):
        """Test updating note content."""
        note = Note.from_content("Original Title", "Original content", [], self.config)
        original_updated_at = note.updated_at
        
        # Update content
        new_content = "Updated content"
        note.update_content(new_content)
        
        assert note.content == new_content
        assert note.updated_at > original_updated_at
        assert note.last_accessed == note.updated_at
    
    def test_note_update_title(self):
        """Test updating note title."""
        note = Note.from_content("Original Title", "Content", [], self.config)
        
        # Update title
        new_title = "New Title"
        note.update_content(note.content, new_title)
        
        assert note.title == new_title
        assert note.friendly_name == "new_title"
    
    def test_note_tag_management(self):
        """Test adding and removing tags."""
        note = Note.from_content("Test", "Content", ["tag1"], self.config)
        
        # Add tag
        note.add_tag("tag2")
        assert "tag2" in note.tags
        assert len(note.tags) == 2
        
        # Remove tag
        note.remove_tag("tag1")
        assert "tag1" not in note.tags
        assert len(note.tags) == 1
        
        # Try adding existing tag
        original_count = len(note.tags)
        note.add_tag("tag2")  # Already exists
        assert len(note.tags) == original_count
    
    def test_note_summary(self):
        """Test note summary generation."""
        content = "This is the first sentence. This is the second sentence. This is the third sentence."
        note = Note.from_content("Test", content, [], self.config)
        
        summary = note.get_summary()
        assert "first sentence" in summary
        assert "second sentence" in summary
        assert "third sentence" not in summary  # Should be truncated
        
        # Test with short content
        short_content = "Short content."
        note_short = Note.from_content("Short", short_content, [], self.config)
        summary_short = note_short.get_summary()
        assert summary_short == short_content
    
    def test_note_frequent_words(self):
        """Test frequent word extraction."""
        content = "This is a test note about testing. Testing is important for test cases."
        note = Note.from_content("Test", content, [], self.config)
        
        frequent_words = note.get_frequent_words(5)
        assert len(frequent_words) <= 5
        
        # Check format: word:count
        for word_count in frequent_words:
            assert ':' in word_count
            word, count = word_count.split(':')
            assert count.isdigit()
            assert int(count) > 0
    
    def test_note_to_dict(self):
        """Test converting note to dictionary."""
        note = Note.from_content("Test", "Content", ["tag"], self.config)
        
        note_dict = note.to_dict()
        
        assert isinstance(note_dict, dict)
        assert note_dict['title'] == "Test"
        assert note_dict['content'] == "Content"
        assert note_dict['tags'] == ["tag"]
        assert note_dict['ulid'] == note.ulid
    
    def test_note_from_dict(self):
        """Test creating note from dictionary."""
        original_note = Note.from_content("Test", "Content", ["tag"], self.config)
        note_dict = original_note.to_dict()
        
        restored_note = Note.from_dict(note_dict)
        
        assert restored_note.ulid == original_note.ulid
        assert restored_note.title == original_note.title
        assert restored_note.content == original_note.content
        assert restored_note.tags == original_note.tags
    
    def test_filename_parsing(self):
        """Test parsing filename components."""
        filename = "01KFD4HBSPS71FAMJ2E1HRXZ4R_20260120143000_test_note.md"
        
        ulid, date_key, friendly_name = Note._parse_filename(filename)
        
        assert ulid == "01KFD4HBSPS71FAMJ2E1HRXZ4R"
        assert date_key == "20260120143000"
        assert friendly_name == "test_note"
    
    def test_filename_parsing_invalid(self):
        """Test parsing invalid filenames."""
        # Invalid extension
        with pytest.raises(ValueError):
            Note._parse_filename("note.txt")
        
        # Invalid format
        with pytest.raises(ValueError):
            Note._parse_filename("note.md")
        
        # Invalid ULID
        with pytest.raises(ValueError):
            Note._parse_filename("INVALID_20260120143000_note.md")
        
        # Invalid date_key
        with pytest.raises(ValueError):
            Note._parse_filename("01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I3_INVALID_note.md")
    
    def test_note_content_size_validation(self):
        """Test content size validation."""
        # Create config with small max size
        small_config = Config()
        small_config.set("notes", "max_file_size", 100)  # 100 bytes
        
        # Create note with content that's too large
        large_content = "x" * 200  # 200 characters
        note = Note.from_content("Large", large_content, [], small_config)
        
        with pytest.raises(ValueError, match="Content too large"):
            note.save(small_config)
    
    def test_note_sanitization(self):
        """Test filename sanitization."""
        # Test with special characters
        note = Note.from_content("Test @#$%", "Content", [], self.config)
        assert note.friendly_name == "test"
        
        # Test with unicode
        note = Note.from_content("Café Test", "Content", [], self.config)
        assert "cafe" in note.friendly_name.lower()
        
        # Test with very long title
        long_title = "x" * 100
        note = Note.from_content(long_title, "Content", [], self.config)
        assert len(note.friendly_name) <= 50
