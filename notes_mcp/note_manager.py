"""
High-level note management for Notes MCP server.
"""

import os
from typing import Dict, List, Optional, Any
import logging

from .config import Config
from .note import Note
from .index_manager import IndexManager
from .utils import ensure_directory, validate_path
from .semantic_engine import SemanticEngine

logger = logging.getLogger(__name__)


class NoteManager:
    """High-level manager for note operations."""
    
    def __init__(self, config: Config = None):
        """Initialize note manager.

        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self.index_manager = IndexManager(self.config)

        # Initialise semantic search engine
        notes_dir = self.config.get_notes_directory()
        self.semantic_engine = SemanticEngine(notes_dir, self.config)

        # Ensure notes directory exists
        ensure_directory(notes_dir)
    
    def create_note(self, title: str, content: str, tags: List[str] = None) -> Note:
        """Create a new note.

        Args:
            title: Note title
            content: Note content (markdown)
            tags: List of tags

        Returns:
            Created note

        Raises:
            ValueError: If title or content is invalid
        """
        # Validate inputs
        if not title or not title.strip():
            raise ValueError("Title cannot be empty")

        if not content or not content.strip():
            raise ValueError("Content cannot be empty")

        # Create note
        note = Note.from_content(title, content, tags, self.config)

        # Save note to file
        note.save(self.config)

        # Add to index
        self.index_manager.add_note(note)

        # Add to semantic index
        self.semantic_engine.add_note(note)

        logger.info(f"Created note: {note.title} ({note.ulid})")
        return note
    
    def get_note(self, ulid: str, include_content: bool = True) -> Optional[Note]:
        """Get a note by ULID.
        
        Args:
            ulid: ULID of the note
            include_content: Whether to load the full content from file
            
        Returns:
            Note instance or None if not found
        """
        # Get note from index
        note = self.index_manager.get_note(ulid)
        if not note:
            return None
        
        # Load content from file if requested
        if include_content and note.file_path and os.path.exists(note.file_path):
            try:
                full_note = Note.from_file(note.file_path)
                
                # Update last accessed
                full_note.last_accessed = note.last_accessed
                self.index_manager.update_note(full_note)
                
                return full_note
            except Exception as e:
                logger.error(f"Error loading note content: {e}")
                return note
        
        return note
    
    def update_note(self, ulid: str, title: str = None, content: str = None, 
                   tags: List[str] = None, replaced_by: str = None) -> Optional[Note]:
        """Update an existing note.
        
        Args:
            ulid: ULID of the note to update
            title: New title (optional)
            content: New content (optional)
            tags: New tags (optional)
            replaced_by: ULID of the note that replaced this one (for archival)
            
        Returns:
            Updated note or None if not found
        """
        # Get existing note
        note = self.get_note(ulid, include_content=True)
        if not note:
            return None
        
        # Update fields
        updated = False
        if title is not None and title != note.title:
            note.update_content(note.content, title)
            updated = True
        
        if content is not None and content != note.content:
            note.update_content(content, note.title)
            updated = True
        
        if tags is not None and tags != note.tags:
            note.tags = tags
            note.updated_at = note.last_accessed
            updated = True
        
        if replaced_by is not None and replaced_by != note.replaced_by:
            note.replaced_by = replaced_by
            note.updated_at = note.last_accessed
            updated = True
        
        if updated:
            # Save changes
            note.save(self.config)
            self.index_manager.update_note(note)

            # Update semantic index (remove and re-add)
            self.semantic_engine.remove_note(ulid)
            self.semantic_engine.add_note(note)

            logger.info(f"Updated note: {note.title} ({note.ulid})")

        return note
    
    def delete_note(self, ulid: str) -> bool:
        """Delete a note.
        
        Args:
            ulid: ULID of the note to delete
            
        Returns:
            True if note was deleted, False if not found
        """
        # Get note from index
        note = self.index_manager.get_note(ulid)
        if not note:
            return False
        
        # Delete file if it exists
        if note.file_path and os.path.exists(note.file_path):
            try:
                os.remove(note.file_path)
                logger.info(f"Deleted note file: {note.file_path}")
            except Exception as e:
                logger.error(f"Error deleting note file: {e}")
        
        # Remove from index
        removed = self.index_manager.remove_note(ulid)

        # Remove from semantic index
        self.semantic_engine.remove_note(ulid)

        if removed:
            logger.info(f"Deleted note: {ulid}")

        return removed
    
    def find_notes(self, query: str = None, tags: List[str] = None, 
                   title: str = None, date_range: tuple = None,
                   limit: int = None) -> List[Note]:
        """Find notes matching various criteria.
        
        Args:
            query: Text search query
            tags: List of tags to match
            title: Title to search for
            date_range: Tuple of (start_date, end_date) in YYYYMMDD format
            limit: Maximum number of results
            
        Returns:
            List of matching notes
        """
        # If multiple criteria are specified, we need to find intersection
        criteria_count = sum(1 for x in [query, tags, title, date_range] if x is not None)
        
        if criteria_count <= 1:
            # Simple case - just search by the specified criteria
            results = []
            
            if query:
                results = self.index_manager.search_text(query)
            elif tags:
                results = self.index_manager.find_by_tags(tags)
            elif title:
                results = self.index_manager.find_by_title(title, exact_match=True)
            elif date_range:
                start_date, end_date = date_range
                results = self.index_manager.find_by_date_range(start_date, end_date)
            else:
                # No criteria specified, return all notes
                results = self.index_manager.get_all_notes()
        else:
            # Multiple criteria - find intersection
            all_results = []
            
            if query:
                all_results.append(self.index_manager.search_text(query))
            if tags:
                all_results.append(self.index_manager.find_by_tags(tags))
            if title:
                all_results.append(self.index_manager.find_by_title(title, exact_match=True))
            if date_range:
                start_date, end_date = date_range
                all_results.append(self.index_manager.find_by_date_range(start_date, end_date))
            
            # Find intersection of all result sets
            if all_results:
                # Start with the first set (use ULIDs for comparison)
                result_ulids = {note.ulid for note in all_results[0]}
                
                # Intersect with each subsequent set
                for result_set in all_results[1:]:
                    result_ulids = result_ulids.intersection({note.ulid for note in result_set})
                
                # Convert back to note objects
                results = [note for note in all_results[0] if note.ulid in result_ulids]
            else:
                results = []
        
        # Apply limit
        if limit:
            results = results[:limit]
        
        return results
    
    def list_notes(self, limit: int = 30, from_date: str = None) -> List[Note]:
        """List notes ordered by created date (newest first).

        Args:
            limit: Maximum number of notes to return
            from_date: ISO date string — only return notes created on or after this date

        Returns:
            List of notes ordered by created_at DESC
        """
        return self.index_manager.list_notes(limit=limit, from_date=from_date)

    def get_recent_notes(self, limit: int = 10) -> List[Note]:
        """Get recently updated notes.
        
        Args:
            limit: Maximum number of notes to return
            
        Returns:
            List of recent notes
        """
        return self.index_manager.get_recent_notes(limit)
    
    def get_all_tags(self) -> List[str]:
        """Get all unique tags from the index.
        
        Returns:
            List of unique tags
        """
        notes = self.index_manager.get_all_notes()
        all_tags = set()
        
        for note in notes:
            all_tags.update(note.tags)
        
        return sorted(list(all_tags))
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get statistics about the notes collection.
        
        Returns:
            Dictionary with statistics
        """
        stats = self.index_manager.get_statistics()
        
        # Add additional statistics
        stats['notes_directory'] = self.config.get_notes_directory()
        stats['index_file'] = self.index_manager.index_file
        
        return stats
    
    def rebuild_index(self) -> int:
        """Rebuild the entire index from files.

        Returns:
            Number of notes indexed
        """
        count = self.index_manager.rebuild_index()

        # Also rebuild semantic index
        notes = self.index_manager.get_all_notes()
        self.semantic_engine.rebuild_index(notes)

        return count
    
    def validate_index(self) -> Dict[str, Any]:
        """Validate the index for consistency.
        
        Returns:
            Dictionary with validation results
        """
        return self.index_manager.validate_index()
    
    def import_note_from_file(self, file_path: str) -> Note:
        """Import a note from an existing markdown file.
        
        Args:
            file_path: Path to the markdown file
            
        Returns:
            Imported note
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is invalid
        """
        # Validate path
        if not validate_path(file_path, self.config.get_notes_directory()):
            raise ValueError(f"Invalid file path: {file_path}")
        
        # Load note from file
        note = Note.from_file(file_path)
        
        # Check if note already exists in index
        existing = self.index_manager.get_note(note.ulid)
        if existing:
            logger.warning(f"Note {note.ulid} already exists in index, updating")
        
        # Add to index
        self.index_manager.update_note(note)
        
        logger.info(f"Imported note: {note.title} ({note.ulid})")
        return note
    
    def export_note_to_file(self, ulid: str, export_path: str) -> str:
        """Export a note to a file.
        
        Args:
            ulid: ULID of the note to export
            export_path: Path where to export the note
            
        Returns:
            Path to the exported file
            
        Raises:
            FileNotFoundError: If note doesn't exist
        """
        # Get note with full content
        note = self.get_note(ulid, include_content=True)
        if not note:
            raise FileNotFoundError(f"Note not found: {ulid}")
        
        # Validate export path
        if not validate_path(export_path, self.config.get_notes_directory()):
            raise ValueError(f"Invalid export path: {export_path}")
        
        # Ensure export directory exists
        export_dir = os.path.dirname(export_path)
        if export_dir:
            ensure_directory(export_dir)
        
        # Save note to export path
        original_path = note.file_path
        note.file_path = export_path
        note.save(self.config)
        note.file_path = original_path  # Restore original path
        
        logger.info(f"Exported note {ulid} to {export_path}")
        return export_path
    
    def search_notes_advanced(self, query: str, fuzzy_threshold: float = 0.8,
                            boost_recent: bool = True, boost_tags: List[str] = None) -> List[Dict[str, Any]]:
        """Advanced search with scoring and ranking.
        
        Args:
            query: Search query
            fuzzy_threshold: Threshold for fuzzy matching
            boost_recent: Whether to boost recent notes
            boost_tags: Tags to boost in ranking
            
        Returns:
            List of notes with scores
        """
        # Basic text search
        notes = self.index_manager.search_text(query)
        
        # Calculate scores
        scored_notes = []
        for note in notes:
            score = 0.0
            
            # Title match (highest weight)
            if query.lower() in note.title.lower():
                score += 1.0
            
            # Summary match
            if query.lower() in note.get_summary().lower():
                score += 0.5
            
            # Tag boost
            if boost_tags:
                matching_tags = set(note.tags) & set(boost_tags)
                score += len(matching_tags) * 0.3
            
            # Recent boost
            if boost_recent:
                # Simple recency scoring based on days since update
                from datetime import datetime, timezone
                try:
                    updated_dt = datetime.fromisoformat(note.updated_at.replace('Z', '+00:00'))
                    days_ago = (datetime.now(timezone.utc) - updated_dt).days
                    recency_score = max(0, 1.0 - (days_ago / 365))  # Decay over a year
                    score += recency_score * 0.2
                except:
                    pass  # Skip if date parsing fails
            
            scored_notes.append({
                'note': note,
                'score': score
            })
        
        # Sort by score (descending)
        scored_notes.sort(key=lambda x: x['score'], reverse=True)
        
        return scored_notes
