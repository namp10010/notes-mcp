"""
Tests for CLI tools (delete-note, list-notes).
"""

import tempfile
import shutil
from unittest.mock import patch

from notes_mcp.cli_tools import CLIToolInterface
from notes_mcp.config import Config


class TestCLIDeleteNote:
    """Test CLIToolInterface.delete_note."""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.cli = CLIToolInterface(notes_dir=self.temp_dir)

    def teardown_method(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_delete_note_success(self):
        """Create a note then delete it with force=True."""
        result = self.cli.create_note("To Delete", "Some content", tags=["temp"])
        assert result["success"]
        ulid = result["note"]["ulid"]

        result = self.cli.delete_note(ulid, force=True)
        assert result["success"]
        assert result["deleted_ulid"] == ulid
        assert result["title"] == "To Delete"

        # Confirm it's gone
        get_result = self.cli.get_note(ulid)
        assert not get_result["success"]

    def test_delete_note_not_found(self):
        """Deleting a nonexistent ULID returns an error."""
        result = self.cli.delete_note("00000000000000000000000000", force=True)
        assert not result["success"]
        assert "not found" in result["error"].lower()

    def test_delete_note_cancelled(self):
        """User answering 'n' cancels deletion."""
        result = self.cli.create_note("Keep Me", "Content")
        assert result["success"]
        ulid = result["note"]["ulid"]

        with patch("builtins.input", return_value="n"):
            result = self.cli.delete_note(ulid, force=False)

        assert not result["success"]
        assert "cancelled" in result["error"].lower()

        # Note should still exist
        get_result = self.cli.get_note(ulid)
        assert get_result["success"]

    def test_delete_note_confirmed(self):
        """User answering 'y' proceeds with deletion."""
        result = self.cli.create_note("Delete Me", "Content")
        assert result["success"]
        ulid = result["note"]["ulid"]

        with patch("builtins.input", return_value="y"):
            result = self.cli.delete_note(ulid, force=False)

        assert result["success"]
        assert result["deleted_ulid"] == ulid


class TestCLIListNotes:
    """Test CLIToolInterface.list_notes."""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.cli = CLIToolInterface(notes_dir=self.temp_dir)

    def teardown_method(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_list_notes_empty(self):
        """Listing with no notes returns empty list."""
        result = self.cli.list_notes()
        assert result["success"]
        assert result["total"] == 0
        assert result["notes"] == []

    def test_list_notes_with_results(self):
        """Create two notes and verify they appear in the list."""
        self.cli.create_note("Alpha", "Content A", tags=["a"])
        self.cli.create_note("Beta", "Content B", tags=["b"])

        result = self.cli.list_notes()
        assert result["success"]
        assert result["total"] == 2
        titles = {n["title"] for n in result["notes"]}
        assert titles == {"Alpha", "Beta"}

    def test_list_notes_tag_filter(self):
        """Filtering by tag returns only matching notes."""
        self.cli.create_note("Tagged", "Content", tags=["special"])
        self.cli.create_note("Untagged", "Content", tags=["other"])

        result = self.cli.list_notes(tags=["special"])
        assert result["success"]
        assert result["total"] == 1
        assert result["notes"][0]["title"] == "Tagged"

    def test_list_notes_sort_title(self):
        """Sorting by title returns alphabetical order."""
        self.cli.create_note("Zulu", "Content")
        self.cli.create_note("Alpha", "Content")
        self.cli.create_note("Mike", "Content")

        result = self.cli.list_notes(sort="title")
        assert result["success"]
        titles = [n["title"] for n in result["notes"]]
        assert titles == ["Alpha", "Mike", "Zulu"]

    def test_list_notes_limit(self):
        """Limit restricts the number of returned notes."""
        for i in range(5):
            self.cli.create_note(f"Note {i}", f"Content {i}")

        result = self.cli.list_notes(limit=3)
        assert result["success"]
        assert result["total"] == 3
        assert len(result["notes"]) == 3
