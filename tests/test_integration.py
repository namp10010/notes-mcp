"""
Integration tests for Notes MCP server.

Tests full workflows and MCP server tool integration.
"""

import asyncio
import os
import tempfile
import pytest
from pathlib import Path

from notes_mcp.server import NotesMCPServer, create_server
from notes_mcp.note_manager import NoteManager
from notes_mcp.index_manager import IndexManager
from notes_mcp.search_engine import SearchEngine
from notes_mcp.config import Config


class TestMCPServerTools:
    """Test MCP server tool implementations."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)

        # Patch the server to use our temp directory
        self.server = NotesMCPServer()
        self.server.config = self.config
        self.server.note_manager = NoteManager(self.config)
        self.server.search_engine = SearchEngine(self.server.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_create_note_success(self):
        """Test creating a note via MCP tool."""
        result = await self.server.create_note(
            title="Test Note",
            content="This is test content.",
            tags=["test", "integration"]
        )

        assert result["success"] is True
        assert "note" in result
        assert result["note"]["title"] == "Test Note"
        assert result["note"]["tags"] == ["test", "integration"]
        assert result["note"]["ulid"] is not None
        assert result["note"]["file_path"] is not None

        # Verify file was created
        assert os.path.exists(result["note"]["file_path"])

    @pytest.mark.asyncio
    async def test_create_note_failure(self):
        """Test creating a note with invalid input."""
        result = await self.server.create_note(
            title="",
            content="Content"
        )

        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_note_success(self):
        """Test retrieving a note via MCP tool."""
        # Create a note first
        create_result = await self.server.create_note(
            title="Get Test",
            content="Content to retrieve.",
            tags=["get"]
        )
        ulid = create_result["note"]["ulid"]

        # Get the note
        result = await self.server.get_note(
            identifier=ulid,
            include_metadata=True,
            include_content=True
        )

        assert result["success"] is True
        assert result["note"]["ulid"] == ulid
        assert result["note"]["title"] == "Get Test"
        assert result["note"]["content"] == "Content to retrieve."

    @pytest.mark.asyncio
    async def test_get_note_not_found(self):
        """Test retrieving a non-existent note."""
        result = await self.server.get_note(
            identifier="nonexistent123",
            include_metadata=True,
            include_content=True
        )

        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_find_note_by_tags(self):
        """Test finding notes by tags via MCP tool."""
        # Create some notes
        await self.server.create_note(
            title="Python Note",
            content="About Python.",
            tags=["python", "programming"]
        )
        await self.server.create_note(
            title="JavaScript Note",
            content="About JavaScript.",
            tags=["javascript", "programming"]
        )
        await self.server.create_note(
            title="Meeting Note",
            content="Meeting notes.",
            tags=["meeting"]
        )

        # Find by tag
        result = await self.server.find_note(tags=["programming"])

        assert result["success"] is True
        assert len(result["notes"]) == 2

    @pytest.mark.asyncio
    async def test_find_note_by_date_range(self):
        """Test finding notes by date range via MCP tool."""
        # Create a note
        create_result = await self.server.create_note(
            title="Today Note",
            content="Created today.",
            tags=["today"]
        )
        date_key = create_result["note"]["date_key"][:8]

        # Find by date range (today)
        result = await self.server.find_note(
            date_from=date_key,
            date_to=date_key
        )

        assert result["success"] is True
        assert len(result["notes"]) >= 1

    @pytest.mark.asyncio
    async def test_find_note_by_pattern(self):
        """Test finding notes by friendly name pattern via MCP tool."""
        await self.server.create_note(
            title="Python Programming Guide",
            content="A guide to Python.",
            tags=["python"]
        )
        await self.server.create_note(
            title="Meeting Notes",
            content="Notes from meeting.",
            tags=["meeting"]
        )

        # Find by pattern
        result = await self.server.find_note(
            friendly_name_pattern=".*python.*"
        )

        assert result["success"] is True
        assert len(result["notes"]) == 1
        assert "python" in result["notes"][0]["friendly_name"].lower()

    @pytest.mark.asyncio
    async def test_find_note_no_criteria(self):
        """Test finding notes with no criteria returns all."""
        # Create some notes
        await self.server.create_note(title="Note 1", content="Content 1")
        await self.server.create_note(title="Note 2", content="Content 2")

        result = await self.server.find_note()

        assert result["success"] is True
        assert len(result["notes"]) == 2

    @pytest.mark.asyncio
    async def test_search_note_exact(self):
        """Test searching notes with exact match via MCP tool."""
        await self.server.create_note(
            title="Python Tutorial",
            content="Learn Python programming with examples.",
            tags=["python", "tutorial"]
        )
        await self.server.create_note(
            title="JavaScript Guide",
            content="JavaScript basics.",
            tags=["javascript"]
        )

        # Search for Python
        result = await self.server.search_note(
            query="Python",
            fuzzy=False,
            limit=10
        )

        assert result["success"] is True
        assert len(result["notes"]) >= 1
        assert any("Python" in n["title"] for n in result["notes"])

    @pytest.mark.asyncio
    async def test_search_note_fuzzy(self):
        """Test searching notes with fuzzy matching via MCP tool."""
        await self.server.create_note(
            title="Python Programming",
            content="Python is great.",
            tags=["python"]
        )

        # Search with typo
        result = await self.server.search_note(
            query="Pythn",
            fuzzy=True,
            limit=10
        )

        assert result["success"] is True
        # Should find Python note with fuzzy matching
        assert len(result["notes"]) >= 1

    @pytest.mark.asyncio
    async def test_search_note_with_fields(self):
        """Test searching notes in specific fields."""
        await self.server.create_note(
            title="Important Meeting",
            content="Discussed project timeline.",
            tags=["meeting", "important"]
        )

        # Search in title only
        result = await self.server.search_note(
            query="Meeting",
            search_in=["title"],
            fuzzy=False
        )

        assert result["success"] is True
        assert len(result["notes"]) >= 1

    @pytest.mark.asyncio
    async def test_search_note_no_results(self):
        """Test searching notes with no matches."""
        await self.server.create_note(
            title="Test Note",
            content="Some content.",
            tags=["test"]
        )

        result = await self.server.search_note(
            query="nonexistentterm12345",
            fuzzy=False
        )

        assert result["success"] is True
        assert len(result["notes"]) == 0

    @pytest.mark.asyncio
    async def test_search_note_relevance_scoring(self):
        """Test that search results include relevance scores."""
        await self.server.create_note(
            title="Python Python Python",
            content="Python everywhere.",
            tags=["python"]
        )
        await self.server.create_note(
            title="Some Note",
            content="Mentions Python once.",
            tags=["other"]
        )

        result = await self.server.search_note(
            query="Python",
            fuzzy=False
        )

        assert result["success"] is True
        assert len(result["notes"]) >= 1
        # Check that relevance_score is present
        assert "relevance_score" in result["notes"][0]
        # First result should have higher or equal score
        if len(result["notes"]) > 1:
            assert result["notes"][0]["relevance_score"] >= result["notes"][1]["relevance_score"]


class TestFullWorkflow:
    """Test complete note management workflows."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_update_search_delete_workflow(self):
        """Test full CRUD workflow."""
        # Create
        note = self.note_manager.create_note(
            title="Workflow Test",
            content="Initial content.",
            tags=["workflow", "test"]
        )
        ulid = note.ulid

        # Verify in index
        indexed = self.note_manager.index_manager.get_note(ulid)
        assert indexed is not None
        assert indexed.title == "Workflow Test"

        # Update
        updated = self.note_manager.update_note(
            ulid,
            content="Updated content.",
            tags=["workflow", "test", "updated"]
        )
        assert updated is not None
        assert "updated" in updated.tags

        # Search
        results = self.search_engine.search_notes("workflow")
        assert len(results) >= 1
        assert any(r.note.ulid == ulid for r in results)

        # Delete
        deleted = self.note_manager.delete_note(ulid)
        assert deleted is True

        # Verify deleted
        assert self.note_manager.get_note(ulid) is None

    def test_index_consistency_after_operations(self):
        """Test that index stays consistent after various operations."""
        # Create multiple notes
        notes = []
        for i in range(5):
            note = self.note_manager.create_note(
                title=f"Note {i}",
                content=f"Content for note {i}.",
                tags=[f"tag{i}"]
            )
            notes.append(note)

        # Verify all in index
        all_notes = self.note_manager.index_manager.get_all_notes()
        assert len(all_notes) == 5

        # Delete some
        self.note_manager.delete_note(notes[0].ulid)
        self.note_manager.delete_note(notes[2].ulid)

        # Verify index updated
        all_notes = self.note_manager.index_manager.get_all_notes()
        assert len(all_notes) == 3

        # Validate index
        validation = self.note_manager.validate_index()
        assert validation["valid"] is True
        assert len(validation["missing_files"]) == 0

    def test_search_after_multiple_operations(self):
        """Test search works correctly after multiple operations."""
        # Create notes
        self.note_manager.create_note(
            title="Alpha Document",
            content="Alpha content here.",
            tags=["alpha"]
        )
        note_beta = self.note_manager.create_note(
            title="Beta Document",
            content="Beta content here.",
            tags=["beta"]
        )
        self.note_manager.create_note(
            title="Gamma Document",
            content="Gamma content here.",
            tags=["gamma"]
        )

        # Update one
        self.note_manager.update_note(
            note_beta.ulid,
            content="Updated beta content with alpha keyword."
        )

        # Search should find both alpha notes
        results = self.search_engine.search_notes("alpha")
        assert len(results) >= 1

        # Delete alpha note
        alpha_notes = self.search_engine.find_notes(tags=["alpha"])
        for note in alpha_notes:
            self.note_manager.delete_note(note.ulid)

        # Search should not find deleted note
        results = self.search_engine.search_notes("Alpha Document")
        assert not any("Alpha Document" in r.note.title for r in results)

    def test_rebuild_index_restores_consistency(self):
        """Test that rebuilding index restores consistency."""
        # Create notes
        note1 = self.note_manager.create_note(
            title="Rebuild Test 1",
            content="Content 1.",
            tags=["rebuild"]
        )
        note2 = self.note_manager.create_note(
            title="Rebuild Test 2",
            content="Content 2.",
            tags=["rebuild"]
        )

        # Manually corrupt index by removing an entry via SQL
        import sqlite3
        conn = sqlite3.connect(self.note_manager.index_manager.index_file)
        conn.execute("DELETE FROM notes WHERE ulid = ?", (note1.ulid,))
        conn.commit()
        conn.close()

        # Verify corruption
        assert self.note_manager.index_manager.get_note(note1.ulid) is None

        # Rebuild index
        count = self.note_manager.rebuild_index()
        assert count == 2

        # Verify restored
        assert self.note_manager.index_manager.get_note(note1.ulid) is not None
        assert self.note_manager.index_manager.get_note(note2.ulid) is not None


class TestCreateServerFunction:
    """Test the create_server factory function."""

    def test_create_server_returns_server(self):
        """Test that create_server returns a valid MCP server."""
        import shutil
        from mcp.server import Server
        from unittest.mock import patch, MagicMock
        
        # Create a temporary directory for the test
        temp_dir = tempfile.mkdtemp()
        try:
            # Patch the Config to use the temporary directory
            with patch('notes_mcp.server.Config') as mock_config_class:
                mock_config = MagicMock()
                mock_config.get_notes_directory.return_value = temp_dir
                
                def mock_get(section, key, default=None):
                    config_map = {
                        ('notes', 'directory'): temp_dir,
                        ('search', 'max_results'): 50,
                        ('search', 'enable_semantic'): True
                    }
                    return config_map.get((section, key), default)
                
                mock_config.get.side_effect = mock_get
                mock_config_class.return_value = mock_config
                
                server = create_server()
            
            assert isinstance(server, Server)
            assert server.name == "notes-mcp"
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
