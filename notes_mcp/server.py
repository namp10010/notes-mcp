"""
MCP Server for Notes MCP application.
"""

import argparse
import asyncio
import json
import logging
import sys
from typing import Any, Dict, List

try:
    from mcp.server import Server, NotificationOptions
    from mcp.server.stdio import stdio_server
    from mcp import types
except ImportError:
    print("MCP library not found. Install with: pip install mcp", file=sys.stderr)
    sys.exit(1)

from .config import Config
from .note_manager import NoteManager

logger = logging.getLogger(__name__)


class NotesMCPServer:
    """Notes MCP Server implementation."""
    
    def __init__(self):
        """Initialize the server."""
        self.config = Config()
        self.note_manager = NoteManager(self.config)
    
    async def create_note(self, title: str, content: str, tags: List[str] = None, 
                       friendly_name: str = None, date: str = None) -> Dict[str, Any]:
        """Create a new note.
        
        Args:
            title: Note title
            content: Markdown content
            tags: List of tags
            friendly_name: Custom friendly name
            date: Custom date in YYYYMMDDHHmmss format
            
        Returns:
            Created note information
        """
        try:
            note = self.note_manager.create_note(title, content, tags)
            
            return {
                "success": True,
                "note": {
                    "ulid": note.ulid,
                    "title": note.title,
                    "friendly_name": note.friendly_name,
                    "date_key": note.date_key,
                    "tags": note.tags,
                    "file_path": note.file_path,
                    "created_at": note.created_at,
                    "updated_at": note.updated_at,
                    "last_accessed": note.last_accessed
                }
            }
        except Exception as e:
            logger.error(f"Error creating note: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def get_note(self, identifier: str, include_metadata: bool = True, 
                     include_content: bool = True) -> Dict[str, Any]:
        """Get a note by ULID or filename.
        
        Args:
            identifier: ULID or filename
            include_metadata: Include frontmatter metadata
            include_content: Include note body
            
        Returns:
            Note information
        """
        try:
            # Try to find by ULID first, then by filename
            note = self.note_manager.get_note(identifier, include_content)
            
            if not note:
                return {
                    "success": False,
                    "error": f"Note not found: {identifier}"
                }
            
            result = {
                "success": True,
                "note": {
                    "ulid": note.ulid,
                    "title": note.title,
                    "friendly_name": note.friendly_name,
                    "date_key": note.date_key,
                    "tags": note.tags,
                    "file_path": note.file_path,
                    "created_at": note.created_at,
                    "updated_at": note.updated_at,
                    "last_accessed": note.last_accessed
                }
            }
            
            if include_content:
                result["note"]["content"] = note.content
            
            if include_metadata:
                result["note"]["file_size"] = note.file_size
                result["note"]["checksum"] = note.checksum
            
            return result
        except Exception as e:
            logger.error(f"Error getting note: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def find_note(self, date_from: str = None, date_to: str = None, tags: List[str] = None,
                     friendly_name_pattern: str = None, limit: int = 50) -> Dict[str, Any]:
        """Find notes by criteria.
        
        Args:
            date_from: Start date in YYYYMMDDHHmmss format
            date_to: End date in YYYYMMDDHHmmss format
            tags: Filter by tags
            friendly_name_pattern: Regex pattern for friendly name
            limit: Maximum results
            
        Returns:
            List of matching notes
        """
        try:
            notes = []
            
            # Build search criteria
            query = None
            date_range = None
            
            if date_from and date_to:
                date_range = (date_from, date_to)
            
            # Use find_notes with combined criteria
            found_notes = self.note_manager.find_notes(
                query=query,
                tags=tags,
                date_range=date_range,
                limit=limit
            )
            
            # Filter by friendly name pattern if specified
            if friendly_name_pattern:
                import re
                pattern = re.compile(friendly_name_pattern, re.IGNORECASE)
                found_notes = [
                    note for note in found_notes
                    if pattern.search(note.friendly_name)
                ]
            
            return {
                "success": True,
                "notes": [
                    {
                        "ulid": note.ulid,
                        "title": note.title,
                        "friendly_name": note.friendly_name,
                        "date_key": note.date_key,
                        "tags": note.tags,
                        "file_path": note.file_path,
                        "created_at": note.created_at,
                        "updated_at": note.updated_at,
                        "last_accessed": note.last_accessed,
                        "summary": note.get_summary()
                    }
                    for note in found_notes
                ]
            }
        except Exception as e:
            logger.error(f"Error finding notes: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def search_note(self, query: str, search_in: List[str] = None, 
                        fuzzy: bool = False, limit: int = 50) -> Dict[str, Any]:
        """Search notes by content.
        
        Args:
            query: Search query
            search_in: Search targets ["content", "title", "tags", "summary"]
            fuzzy: Enable fuzzy matching
            limit: Maximum results
            
        Returns:
            List of matching notes with scores
        """
        try:
            # For now, implement basic search without fuzzy matching
            notes = self.note_manager.find_notes(query=query, limit=limit)
            
            return {
                "success": True,
                "notes": [
                    {
                        "ulid": note.ulid,
                        "title": note.title,
                        "friendly_name": note.friendly_name,
                        "date_key": note.date_key,
                        "tags": note.tags,
                        "file_path": note.file_path,
                        "created_at": note.created_at,
                        "updated_at": note.updated_at,
                        "last_accessed": note.last_accessed,
                        "summary": note.get_summary(),
                        "relevance_score": 1.0  # Basic scoring
                    }
                    for note in notes
                ]
            }
        except Exception as e:
            logger.error(f"Error searching notes: {e}")
            return {
                "success": False,
                "error": str(e)
            }


def create_server() -> Server:
    """Create and configure the MCP server."""
    server = Server("notes-mcp")
    notes_server = NotesMCPServer()
    
    # Register tools
    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name="create_note",
                description="Create a new note with automatic indexing",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Note title"},
                        "content": {"type": "string", "description": "Markdown content"},
                        "tags": {"type": "array", "items": {"type": "string"}, "description": "User-defined tags"},
                        "friendly_name": {"type": "string", "description": "Custom friendly name"},
                        "date": {"type": "string", "description": "Custom date in YYYYMMDDHHmmss format"}
                    },
                    "required": ["title", "content"]
                }
            ),
            types.Tool(
                name="get_note",
                description="Retrieve a specific note by ULID or filename",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "identifier": {"type": "string", "description": "ULID or filename"},
                        "include_metadata": {"type": "boolean", "description": "Include frontmatter metadata"},
                        "include_content": {"type": "boolean", "description": "Include note body"}
                    },
                    "required": ["identifier"]
                }
            ),
            types.Tool(
                name="find_note",
                description="Find notes by date range, tags, or friendly name pattern",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "date_from": {"type": "string", "description": "Start date (YYYYMMDDHHmmss)"},
                        "date_to": {"type": "string", "description": "End date (YYYYMMDDHHmmss)"},
                        "tags": {"type": "array", "items": {"type": "string"}, "description": "Filter by tags"},
                        "friendly_name_pattern": {"type": "string", "description": "Regex pattern for friendly name"},
                        "limit": {"type": "integer", "description": "Maximum results (default: 50)"}
                    }
                }
            ),
            types.Tool(
                name="search_note",
                description="Full-text search across note content and metadata",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "search_in": {"type": "array", "items": {"type": "string"}, "description": "Search targets"},
                        "fuzzy": {"type": "boolean", "description": "Enable fuzzy matching"},
                        "limit": {"type": "integer", "description": "Maximum results (default: 50)"}
                    },
                    "required": ["query"]
                }
            )
        ]
    
    @server.call_tool()
    async def call_tool(name: str, arguments: Dict[str, Any]) -> list[types.TextContent]:
        if name == "create_note":
            result = await notes_server.create_note(**arguments)
        elif name == "get_note":
            result = await notes_server.get_note(**arguments)
        elif name == "find_note":
            result = await notes_server.find_note(**arguments)
        elif name == "search_note":
            result = await notes_server.search_note(**arguments)
        else:
            raise ValueError(f"Unknown tool: {name}")

        # Return result as JSON text content
        return [types.TextContent(type="text", text=json.dumps(result, indent=2))]
    
    return server


def main():
    """Main entry point for the MCP server."""
    parser = argparse.ArgumentParser(description="Notes MCP Server")
    parser.add_argument("--config", help="Path to configuration file")
    parser.add_argument("--notes-dir", help="Notes directory path")
    parser.add_argument("--status", action="store_true", help="Show server status")
    parser.add_argument("--rebuild-index", action="store_true", help="Rebuild the index")
    parser.add_argument("--validate-index", action="store_true", help="Validate index integrity")
    parser.add_argument("--port", type=int, default=8000, help="Port to run server on")
    parser.add_argument("--host", default="localhost", help="Host to bind server to")
    
    args = parser.parse_args()
    
    # Configure logging to stderr to avoid corrupting stdio JSON-RPC
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stderr
    )
    
    # Handle special commands
    if args.status:
        config = Config()
        if args.config:
            config = Config(args.config)
        elif args.notes_dir:
            config.set("notes", "directory", args.notes_dir)
        
        note_manager = NoteManager(config)
        stats = note_manager.get_statistics()
        
        print("Notes MCP Server Status")
        print("=" * 20)
        print(f"Notes Directory: {stats['notes_directory']}")
        print(f"Total Notes: {stats['total_notes']}")
        print(f"Total Size: {stats['total_size']} bytes")
        print(f"Unique Tags: {stats['unique_tags']}")
        print(f"Index File: {stats['index_file']}")
        return
    
    if args.rebuild_index:
        config = Config()
        if args.config:
            config = Config(args.config)
        elif args.notes_dir:
            config.set("notes", "directory", args.notes_dir)
        
        note_manager = NoteManager(config)
        count = note_manager.rebuild_index()
        print(f"Rebuilt index with {count} notes")
        return
    
    if args.validate_index:
        config = Config()
        if args.config:
            config = Config(args.config)
        elif args.notes_dir:
            config.set("notes", "directory", args.notes_dir)
        
        note_manager = NoteManager(config)
        results = note_manager.validate_index()
        
        print("Index Validation Results")
        print("=" * 20)
        print(f"Valid: {results['valid']}")
        
        if results['errors']:
            print("Errors:")
            for error in results['errors']:
                print(f"  - {error}")
        
        if results['missing_files']:
            print("Missing Files:")
            for ulid in results['missing_files']:
                print(f"  - {ulid}")
        
        if results['orphaned_files']:
            print("Orphaned Files:")
            for file_path in results['orphaned_files']:
                print(f"  - {file_path}")
        
        return
    
    # Create and run server
    server = create_server()

    # Run with stdio
    async def run_server():
        async with stdio_server() as (read_stream, write_stream):
            init_options = server.create_initialization_options(
                notification_options=NotificationOptions(),
                experimental_capabilities={},
            )
            await server.run(
                read_stream,
                write_stream,
                init_options,
            )

    # Log to stderr to avoid corrupting stdio JSON-RPC communication
    logger.info("Starting Notes MCP Server")

    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")


if __name__ == "__main__":
    main()
