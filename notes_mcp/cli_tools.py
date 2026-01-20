#!/usr/bin/env python3
"""
Direct CLI interface for testing MCP tools without stdio communication.
"""

import argparse
import json
import sys
from typing import Dict, Any, List

from .config import Config
from .note_manager import NoteManager


class CLIToolInterface:
    """Direct CLI interface for MCP tools."""
    
    def __init__(self, config_path: str = None, notes_dir: str = None):
        """Initialize the CLI interface."""
        if config_path:
            self.config = Config(config_path)
        else:
            self.config = Config()
        
        if notes_dir:
            self.config.set("notes", "directory", notes_dir)
        
        self.note_manager = NoteManager(self.config)
    
    def create_note(self, title: str, content: str, tags: List[str] = None, 
                   friendly_name: str = None, date: str = None) -> Dict[str, Any]:
        """Create a new note."""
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
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_note(self, identifier: str, include_metadata: bool = True, 
                include_content: bool = True) -> Dict[str, Any]:
        """Get a note by ULID or filename."""
        try:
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
            return {
                "success": False,
                "error": str(e)
            }
    
    def find_note(self, date_from: str = None, date_to: str = None, tags: List[str] = None,
                 friendly_name_pattern: str = None, limit: int = 50) -> Dict[str, Any]:
        """Find notes by criteria."""
        try:
            query = None
            date_range = None
            
            if date_from and date_to:
                date_range = (date_from, date_to)
            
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
            return {
                "success": False,
                "error": str(e)
            }
    
    def search_note(self, query: str, search_in: List[str] = None, 
                   fuzzy: bool = False, limit: int = 50) -> Dict[str, Any]:
        """Search notes by content."""
        try:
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
                        "relevance_score": 1.0
                    }
                    for note in notes
                ]
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Notes MCP CLI Tools")
    parser.add_argument("--config", help="Path to configuration file")
    parser.add_argument("--notes-dir", help="Notes directory path")
    parser.add_argument("--json", action="store_true", help="Output JSON format")
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # create_note command
    create_parser = subparsers.add_parser("create-note", help="Create a new note")
    create_parser.add_argument("title", help="Note title")
    create_parser.add_argument("content", help="Note content")
    create_parser.add_argument("--tags", nargs="*", help="Note tags")
    create_parser.add_argument("--friendly-name", help="Custom friendly name")
    create_parser.add_argument("--date", help="Custom date")
    
    # get_note command
    get_parser = subparsers.add_parser("get-note", help="Get a specific note")
    get_parser.add_argument("identifier", help="ULID or filename")
    get_parser.add_argument("--no-metadata", action="store_true", help="Exclude metadata")
    get_parser.add_argument("--no-content", action="store_true", help="Exclude content")
    
    # find_note command
    find_parser = subparsers.add_parser("find-note", help="Find notes by criteria")
    find_parser.add_argument("--date-from", help="Start date (YYYYMMDDHHmmss)")
    find_parser.add_argument("--date-to", help="End date (YYYYMMDDHHmmss)")
    find_parser.add_argument("--tags", nargs="*", help="Filter by tags")
    find_parser.add_argument("--pattern", help="Friendly name regex pattern")
    find_parser.add_argument("--limit", type=int, default=50, help="Maximum results")
    
    # search_note command
    search_parser = subparsers.add_parser("search-note", help="Search notes")
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument("--limit", type=int, default=50, help="Maximum results")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Initialize CLI interface
    cli = CLIToolInterface(args.config, args.notes_dir)
    
    # Execute command
    result = None
    
    if args.command == "create-note":
        result = cli.create_note(
            title=args.title,
            content=args.content,
            tags=args.tags,
            friendly_name=args.friendly_name,
            date=args.date
        )
    
    elif args.command == "get-note":
        result = cli.get_note(
            identifier=args.identifier,
            include_metadata=not args.no_metadata,
            include_content=not args.no_content
        )
    
    elif args.command == "find-note":
        result = cli.find_note(
            date_from=args.date_from,
            date_to=args.date_to,
            tags=args.tags,
            friendly_name_pattern=args.pattern,
            limit=args.limit
        )
    
    elif args.command == "search-note":
        result = cli.search_note(
            query=args.query,
            limit=args.limit
        )
    
    # Output result
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["success"]:
            print(f"✅ {args.command.replace('-', ' ').title()} successful")
            if args.command == "create-note":
                note = result["note"]
                print(f"Created note: {note['title']}")
                print(f"ULID: {note['ulid']}")
                print(f"File: {note['file_path']}")
            elif args.command == "get-note":
                note = result["note"]
                print(f"Retrieved note: {note['title']}")
                print(f"ULID: {note['ulid']}")
                if "content" in note:
                    print(f"Content: {note['content'][:100]}...")
            elif args.command in ["find-note", "search-note"]:
                notes = result["notes"]
                print(f"Found {len(notes)} notes:")
                for note in notes:
                    print(f"  - {note['title']} ({note['ulid']})")
        else:
            print(f"❌ {args.command.replace('-', ' ').title()} failed")
            print(f"Error: {result['error']}")


if __name__ == "__main__":
    main()
