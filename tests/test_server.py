"""
Tests for the MCP server module.
"""

import os
import sys
import tempfile
import pytest
from unittest.mock import patch, MagicMock
from io import StringIO

from notes_mcp.server import NotesMCPServer, create_server, main
from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager
from notes_mcp.search_engine import SearchEngine


class TestNotesMCPServer:
    """Test NotesMCPServer class."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)

        self.server = NotesMCPServer()
        self.server.config = self.config
        self.server.note_manager = NoteManager(self.config)
        self.server.search_engine = SearchEngine(self.server.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_create_note_with_all_params(self):
        """Test creating a note with all parameters."""
        result = await self.server.create_note(
            title="Full Test",
            content="Full content here.",
            tags=["tag1", "tag2"],
            friendly_name="custom_name",
            date="20260120120000"
        )

        assert result["success"] is True
        assert result["note"]["title"] == "Full Test"

    @pytest.mark.asyncio
    async def test_get_note_without_content(self):
        """Test getting a note without content."""
        create_result = await self.server.create_note(
            title="Test",
            content="Content here.",
            tags=["test"]
        )
        ulid = create_result["note"]["ulid"]

        result = await self.server.get_note(
            identifier=ulid,
            include_metadata=True,
            include_content=False
        )

        assert result["success"] is True
        assert result["note"]["ulid"] == ulid

    @pytest.mark.asyncio
    async def test_get_note_without_metadata(self):
        """Test getting a note without metadata."""
        create_result = await self.server.create_note(
            title="Test",
            content="Content here.",
            tags=["test"]
        )
        ulid = create_result["note"]["ulid"]

        result = await self.server.get_note(
            identifier=ulid,
            include_metadata=False,
            include_content=True
        )

        assert result["success"] is True
        assert result["note"]["ulid"] == ulid

    @pytest.mark.asyncio
    async def test_find_note_with_limit(self):
        """Test finding notes with limit."""
        for i in range(5):
            await self.server.create_note(
                title=f"Note {i}",
                content=f"Content {i}",
                tags=["test"]
            )

        result = await self.server.find_note(limit=3)

        assert result["success"] is True
        assert len(result["notes"]) == 3

    @pytest.mark.asyncio
    async def test_search_note_empty_query(self):
        """Test searching with empty query."""
        await self.server.create_note(
            title="Test",
            content="Content",
            tags=["test"]
        )

        result = await self.server.search_note(query="", fuzzy=False)

        assert result["success"] is True
        assert len(result["notes"]) == 0


class TestCreateServer:
    """Test create_server function."""

    def test_create_server_has_tools(self):
        """Test that created server has registered tools."""
        import shutil
        from mcp.server import Server
        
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


class TestMainFunction:
    """Test main() function CLI handling."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_main_status_command(self):
        """Test --status command."""
        test_args = ["notes-mcp", "--status", "--notes-dir", self.temp_dir]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Notes MCP Server Status" in output
        assert "Notes Directory:" in output

    def test_main_rebuild_index_command(self):
        """Test --rebuild-index command."""
        test_args = ["notes-mcp", "--rebuild-index", "--notes-dir", self.temp_dir]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Rebuilt index" in output

    def test_main_validate_index_command(self):
        """Test --validate-index command."""
        test_args = ["notes-mcp", "--validate-index", "--notes-dir", self.temp_dir]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Index Validation Results" in output

    def test_main_status_with_config(self):
        """Test --status command with --config option."""
        # Create a config file
        config_path = os.path.join(self.temp_dir, "test_config.yaml")
        with open(config_path, 'w') as f:
            f.write(f"notes:\n  directory: {self.temp_dir}\n")

        test_args = ["notes-mcp", "--status", "--config", config_path]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Notes MCP Server Status" in output

    def test_main_rebuild_index_with_config(self):
        """Test --rebuild-index command with --config option."""
        config_path = os.path.join(self.temp_dir, "test_config.yaml")
        with open(config_path, 'w') as f:
            f.write(f"notes:\n  directory: {self.temp_dir}\n")

        test_args = ["notes-mcp", "--rebuild-index", "--config", config_path]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Rebuilt index" in output

    def test_main_validate_index_with_config(self):
        """Test --validate-index command with --config option."""
        config_path = os.path.join(self.temp_dir, "test_config.yaml")
        with open(config_path, 'w') as f:
            f.write(f"notes:\n  directory: {self.temp_dir}\n")

        test_args = ["notes-mcp", "--validate-index", "--config", config_path]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Index Validation Results" in output

    def test_main_validate_index_with_issues(self):
        """Test --validate-index command when there are validation issues."""
        # Create a note file without adding to index
        from notes_mcp.note import Note
        from notes_mcp.config import Config

        config = Config()
        config.set("notes", "directory", self.temp_dir)

        note = Note.from_content("Orphaned Note", "Content", [], config)
        note.save(config)

        test_args = ["notes-mcp", "--validate-index", "--notes-dir", self.temp_dir]

        with patch.object(sys, 'argv', test_args):
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                main()
                output = mock_stdout.getvalue()

        assert "Index Validation Results" in output
        assert "Orphaned Files:" in output


class TestServerEdgeCases:
    """Test edge cases in server module."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)

        self.server = NotesMCPServer()
        self.server.config = self.config
        self.server.note_manager = NoteManager(self.config)
        self.server.search_engine = SearchEngine(self.server.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_create_note_exception_handling(self):
        """Test that exceptions are handled in create_note."""
        # Patch note_manager to raise an exception
        with patch.object(self.server.note_manager, 'create_note', side_effect=Exception("Test error")):
            result = await self.server.create_note(
                title="Test",
                content="Content"
            )

        assert result["success"] is False
        assert "error" in result
        assert "Test error" in result["error"]

    @pytest.mark.asyncio
    async def test_get_note_exception_handling(self):
        """Test that exceptions are handled in get_note."""
        with patch.object(self.server.note_manager, 'get_note', side_effect=Exception("Test error")):
            result = await self.server.get_note(identifier="test123")

        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_find_note_exception_handling(self):
        """Test that exceptions are handled in find_note."""
        with patch.object(self.server.search_engine, 'find_notes', side_effect=Exception("Test error")):
            result = await self.server.find_note()

        assert result["success"] is False
        assert "error" in result

    @pytest.mark.asyncio
    async def test_search_note_exception_handling(self):
        """Test that exceptions are handled in search_note."""
        with patch.object(self.server.search_engine, 'search_notes', side_effect=Exception("Test error")):
            result = await self.server.search_note(query="test")

        assert result["success"] is False
        assert "error" in result
