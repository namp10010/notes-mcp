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
from .search_engine import SearchEngine

logger = logging.getLogger(__name__)


class NotesMCPServer:
    """Notes MCP Server implementation."""

    def __init__(self):
        """Initialize the server."""
        self.config = Config()
        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)
    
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
                    "last_accessed": note.last_accessed,
                    "source_dir": note.source_dir,
                    "source_repo": note.source_repo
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
            # Use the search engine for filtering
            found_notes = self.search_engine.find_notes(
                date_from=date_from,
                date_to=date_to,
                tags=tags,
                friendly_name_pattern=friendly_name_pattern,
                limit=limit
            )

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
            # Use the search engine for full-featured search
            results = self.search_engine.search_notes(
                query=query,
                search_in=search_in,
                fuzzy=fuzzy,
                limit=limit
            )

            return {
                "success": True,
                "notes": [
                    {
                        "ulid": result.note.ulid,
                        "title": result.note.title,
                        "friendly_name": result.note.friendly_name,
                        "date_key": result.note.date_key,
                        "tags": result.note.tags,
                        "file_path": result.note.file_path,
                        "created_at": result.note.created_at,
                        "updated_at": result.note.updated_at,
                        "last_accessed": result.note.last_accessed,
                        "summary": result.note.get_summary(),
                        "relevance_score": result.score,
                        "matched_fields": result.matched_fields
                    }
                    for result in results
                ]
            }
        except Exception as e:
            logger.error(f"Error searching notes: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    
    async def list_notes(self, total: int = 30, days: int = 90) -> Dict[str, Any]:
        """List notes ordered by created date (newest first).

        Args:
            total: Number of notes to return
            days: Only include notes created within this many days

        Returns:
            List of notes with title, tags, and ulid
        """
        try:
            from datetime import datetime, timedelta
            from_date = (datetime.now() - timedelta(days=days)).isoformat()
            notes = self.note_manager.list_notes(limit=total, from_date=from_date)

            return {
                "success": True,
                "notes": [
                    {
                        "ulid": note.ulid,
                        "title": note.title,
                        "tags": note.tags,
                        "created_at": note.created_at,
                    }
                    for note in notes
                ],
            }
        except Exception as e:
            logger.error(f"Error listing notes: {e}")
            return {"success": False, "error": str(e)}

    async def update_note(self, content: str, note_id: str = None, title: str = None,
                        tags: List[str] = None) -> Dict[str, Any]:
        """Update an existing note by archiving the old one and creating a new one.
        
        Args:
            content: New note content
            note_id: ULID of the note to update (optional)
            title: New note title; uses existing title if not provided
            tags: New note tags; uses existing tags if not provided
            
        Returns:
            Information about the new and archived notes
        """
        try:
            # Find the existing note
            existing_note = None
            if note_id:
                existing_note = self.note_manager.get_note(note_id, include_content=False)
            elif title:
                # Search for note with matching title
                search_results = self.search_engine.search_notes(title, limit=1, include_archived=False)
                if search_results:
                    existing_note = search_results[0].note
            
            if not existing_note and not title:
                return {
                    "success": False,
                    "error": "Either note_id or title must be provided to identify the note to update"
                }
            
            # Determine the title to use for the new note
            use_title = existing_note.title if existing_note else title
            
            # Create the new note with the same or updated tags
            use_tags = tags if tags is not None else (existing_note.tags if existing_note else None)
            new_note = self.note_manager.create_note(use_title, content, use_tags)
            
            archived_note_id = None
            if existing_note:
                # Archive the old note by adding 'archived' tag and replaced_by field
                updated_tags = list(existing_note.tags) if existing_note.tags else []
                if 'archived' not in updated_tags:
                    updated_tags.append('archived')
                
                self.note_manager.update_note(
                    existing_note.ulid,
                    tags=updated_tags,
                    replaced_by=new_note.ulid
                )
                archived_note_id = existing_note.ulid
            
            return {
                "success": True,
                "new_note": {
                    "ulid": new_note.ulid,
                    "title": new_note.title,
                    "friendly_name": new_note.friendly_name,
                    "date_key": new_note.date_key,
                    "tags": new_note.tags,
                    "file_path": new_note.file_path,
                    "created_at": new_note.created_at,
                    "updated_at": new_note.updated_at,
                    "last_accessed": new_note.last_accessed
                },
                "archived_note_id": archived_note_id
            }
        except Exception as e:
            logger.error(f"Error updating note: {e}")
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
            ),
            types.Tool(
                name="list_notes",
                description="List notes ordered by created date (newest first)",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "total": {
                            "type": "integer",
                            "description": "Number of notes to return (default: 30)",
                        },
                        "days": {
                            "type": "integer",
                            "description": "Only include notes created within this many days (default: 90, i.e. ~3 months)",
                        },
                    },
                }
            ),
            types.Tool(
                name="update_note",
                description="Update an existing note by archiving the old one and creating a new one",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "content": {"type": "string", "description": "New note content"},
                        "note_id": {"type": "string", "description": "ULID of the note to update"},
                        "title": {"type": "string", "description": "New note title"},
                        "tags": {"type": "array", "items": {"type": "string"}, "description": "New tags"}
                    },
                    "required": ["content"]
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
        elif name == "list_notes":
            result = await notes_server.list_notes(**arguments)
        elif name == "update_note":
            result = await notes_server.update_note(**arguments)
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
