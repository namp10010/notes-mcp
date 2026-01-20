"""
Index management for Notes MCP server.
"""

import os
import csv
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging
from filelock import FileLock

from .config import Config
from .note import Note
from .utils import ensure_directory

logger = logging.getLogger(__name__)


class IndexManager:
    """Manages the CSV index file for fast note retrieval."""
    
    def __init__(self, config: Config = None):
        """Initialize index manager.
        
        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self.index_file = self._get_index_file_path()
        self.lock_file = f"{self.index_file}.lock"
        
        # Ensure index directory exists
        ensure_directory(os.path.dirname(self.index_file))
    
    def _get_index_file_path(self) -> str:
        """Get the path to the index file.
        
        Returns:
            Path to .notes_index.csv file
        """
        notes_dir = self.config.get_notes_directory()
        return os.path.join(notes_dir, ".notes_index.csv")
    
    def _get_fieldnames(self) -> List[str]:
        """Get the CSV field names.
        
        Returns:
            List of field names for the index
        """
        return [
            'ulid', 'date_key', 'friendly_name', 'title', 'tags',
            'frequent_words', 'summary', 'file_path', 'created_at',
            'updated_at', 'last_accessed', 'file_size', 'checksum'
        ]
    
    def _note_to_row(self, note: Note) -> Dict[str, str]:
        """Convert a note to a CSV row.
        
        Args:
            note: Note to convert
            
        Returns:
            Dictionary with CSV row data
        """
        # Generate summary and frequent_words if not cached
        summary = note._cached_summary if note._cached_summary is not None else note.get_summary()
        frequent_words_list = note._cached_frequent_words if note._cached_frequent_words is not None else note.get_frequent_words()
        
        return {
            'ulid': note.ulid,
            'date_key': note.date_key,
            'friendly_name': note.friendly_name,
            'title': note.title,
            'tags': ';'.join(note.tags) if note.tags else '',
            'frequent_words': ';'.join(frequent_words_list),
            'summary': summary,
            'file_path': note.file_path or '',
            'created_at': note.created_at,
            'updated_at': note.updated_at,
            'last_accessed': note.last_accessed,
            'file_size': str(note.file_size) if note.file_size else '',
            'checksum': note.checksum or ''
        }
    
    def _row_to_note(self, row: Dict[str, str]) -> Note:
        """Convert a CSV row to a note.
        
        Args:
            row: CSV row data
            
        Returns:
            Note instance
        """
        note = Note(
            ulid=row['ulid'],
            date_key=row['date_key'],
            friendly_name=row['friendly_name'],
            title=row['title'],
            content='',  # Content not stored in index
            tags=row['tags'].split(';') if row['tags'] else [],
            file_path=row['file_path'] if row['file_path'] else None,
            created_at=row['created_at'],
            updated_at=row['updated_at'],
            last_accessed=row['last_accessed'],
            file_size=int(row['file_size']) if row['file_size'] else None,
            checksum=row['checksum'] if row['checksum'] else None
        )
        
        # Store cached summary and frequent_words for search
        note._cached_summary = row['summary']
        note._cached_frequent_words = row['frequent_words'].split(';') if row['frequent_words'] else []
        
        return note
    
    def add_note(self, note: Note) -> None:
        """Add a note to the index.
        
        Args:
            note: Note to add
        """
        with FileLock(self.lock_file):
            # Check if note already exists by reading file directly
            if os.path.exists(self.index_file) and os.path.getsize(self.index_file) > 0:
                try:
                    with open(self.index_file, 'r', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            if row['ulid'] == note.ulid:
                                logger.warning(f"Note {note.ulid} already exists in index, updating")
                                self._update_note_locked(note)
                                return
                except Exception as e:
                    logger.error(f"Error checking for existing note: {e}")
            
            # Append to index
            with open(self.index_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=self._get_fieldnames())
                
                # Create file with header if it doesn't exist
                if os.path.getsize(self.index_file) == 0:
                    writer.writeheader()
                
                writer.writerow(self._note_to_row(note))
            
            logger.info(f"Added note {note.ulid} to index")
    
    def _update_note_locked(self, note: Note) -> None:
        """Update a note in the index (assumes lock is already held).
        
        Args:
            note: Note to update
        """
        notes = self._get_all_notes_locked()
        
        # Find and update the note
        updated = False
        for i, existing_note in enumerate(notes):
            if existing_note.ulid == note.ulid:
                notes[i] = note
                updated = True
                break
        
        if not updated:
            # Note doesn't exist, add it
            notes.append(note)
        
        # Rewrite the entire index
        self._write_all_notes_locked(notes)
        
        logger.info(f"Updated note {note.ulid} in index")
    
    def update_note(self, note: Note) -> None:
        """Update a note in the index.
        
        Args:
            note: Note to update
        """
        with FileLock(self.lock_file):
            notes = self.get_all_notes()
            
            # Find and update the note
            updated = False
            for i, existing_note in enumerate(notes):
                if existing_note.ulid == note.ulid:
                    # Update metadata but keep content reference
                    notes[i] = note
                    updated = True
                    break
            
            if not updated:
                # Note doesn't exist, add it
                notes.append(note)
            
            # Rewrite the entire index
            self._write_all_notes_locked(notes)
            
            logger.info(f"Updated note {note.ulid} in index")
    
    def _get_all_notes_locked(self) -> List[Note]:
        """Get all notes from index (assumes lock is already held).
        
        Returns:
            List of all notes in the index
        """
        notes = []
        
        try:
            with open(self.index_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    try:
                        notes.append(self._row_to_note(row))
                    except Exception as e:
                        logger.warning(f"Error parsing row in index: {e}")
                        continue
        
        except FileNotFoundError:
            logger.info(f"Index file not found: {self.index_file}")
        except Exception as e:
            logger.error(f"Error reading index: {e}")
        
        return notes
    
    def _write_all_notes_locked(self, notes: List[Note]) -> None:
        """Write all notes to the index file (assumes lock is already held).
        
        Args:
            notes: List of notes to write
        """
        with open(self.index_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self._get_fieldnames())
            writer.writeheader()
            
            for note in notes:
                writer.writerow(self._note_to_row(note))
    
    def remove_note(self, ulid: str) -> bool:
        """Remove a note from the index.
        
        Args:
            ulid: ULID of the note to remove
            
        Returns:
            True if note was removed, False if not found
        """
        with FileLock(self.lock_file):
            notes = self.get_all_notes()
            
            # Find and remove the note
            original_count = len(notes)
            notes = [note for note in notes if note.ulid != ulid]
            
            if len(notes) == original_count:
                logger.warning(f"Note {ulid} not found in index")
                return False
            
            # Rewrite the entire index
            self._write_all_notes(notes)
            
            logger.info(f"Removed note {ulid} from index")
            return True
    
    def get_note(self, ulid: str) -> Optional[Note]:
        """Get a note from the index by ULID.
        
        Args:
            ulid: ULID of the note
            
        Returns:
            Note instance or None if not found
        """
        try:
            with open(self.index_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    if row['ulid'] == ulid:
                        return self._row_to_note(row)
        
        except FileNotFoundError:
            logger.info(f"Index file not found: {self.index_file}")
        except Exception as e:
            logger.error(f"Error reading index: {e}")
        
        return None
    
    def get_all_notes(self) -> List[Note]:
        """Get all notes from the index.
        
        Returns:
            List of all notes in the index
        """
        notes = []
        
        try:
            with open(self.index_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    try:
                        notes.append(self._row_to_note(row))
                    except Exception as e:
                        logger.warning(f"Error parsing row in index: {e}")
                        continue
        
        except FileNotFoundError:
            logger.info(f"Index file not found: {self.index_file}")
        except Exception as e:
            logger.error(f"Error reading index: {e}")
        
        return notes
    
    def find_by_title(self, title: str, exact_match: bool = False) -> List[Note]:
        """Find notes by title.
        
        Args:
            title: Title to search for
            exact_match: If True, require exact match; if False, partial match
            
        Returns:
            List of matching notes
        """
        notes = self.get_all_notes()
        
        if exact_match:
            return [note for note in notes if note.title.lower() == title.lower()]
        else:
            return [note for note in notes if title.lower() in note.title.lower()]
    
    def find_by_tags(self, tags: List[str], match_all: bool = False) -> List[Note]:
        """Find notes by tags.
        
        Args:
            tags: List of tags to search for
            match_all: If True, require all tags; if False, any tag
            
        Returns:
            List of matching notes
        """
        notes = self.get_all_notes()
        tags_lower = [tag.lower() for tag in tags]
        
        matching_notes = []
        for note in notes:
            note_tags_lower = [tag.lower() for tag in note.tags]
            
            if match_all:
                # All tags must be present
                if all(tag in note_tags_lower for tag in tags_lower):
                    matching_notes.append(note)
            else:
                # Any tag matches
                if any(tag in note_tags_lower for tag in tags_lower):
                    matching_notes.append(note)
        
        return matching_notes
    
    def find_by_date_range(self, start_date: str, end_date: str) -> List[Note]:
        """Find notes within a date range.
        
        Args:
            start_date: Start date in YYYYMMDD format
            end_date: End date in YYYYMMDD format
            
        Returns:
            List of matching notes
        """
        notes = self.get_all_notes()
        
        matching_notes = []
        for note in notes:
            # Extract date from date_key (YYYYMMDDHHmmss -> YYYYMMDD)
            note_date = note.date_key[:8]
            
            if start_date <= note_date <= end_date:
                matching_notes.append(note)
        
        return matching_notes
    
    def search_text(self, query: str, search_fields: List[str] = None) -> List[Note]:
        """Search for text in notes.
        
        Args:
            query: Text to search for
            search_fields: Fields to search in (default: title, summary, frequent_words)
            
        Returns:
            List of matching notes
        """
        if search_fields is None:
            search_fields = ['title', 'summary', 'frequent_words']
        
        notes = self.get_all_notes()
        query_lower = query.lower()
        
        matching_notes = []
        for note in notes:
            for field in search_fields:
                if field == 'title':
                    field_value = note.title
                elif field == 'summary':
                    field_value = note.get_summary()
                elif field == 'frequent_words':
                    field_value = ';'.join(note.get_frequent_words())
                else:
                    field_value = getattr(note, field, '')
                
                if isinstance(field_value, list):
                    field_value = ';'.join(field_value)
                
                if query_lower in field_value.lower():
                    matching_notes.append(note)
                    break
        
        return matching_notes
    
    def get_recent_notes(self, limit: int = 10) -> List[Note]:
        """Get the most recently updated notes.
        
        Args:
            limit: Maximum number of notes to return
            
        Returns:
            List of recent notes
        """
        notes = self.get_all_notes()
        
        # Sort by updated_at (most recent first)
        notes.sort(key=lambda note: note.updated_at, reverse=True)
        
        return notes[:limit]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get index statistics.
        
        Returns:
            Dictionary with statistics
        """
        notes = self.get_all_notes()
        
        if not notes:
            return {
                'total_notes': 0,
                'total_size': 0,
                'unique_tags': 0,
                'date_range': None
            }
        
        # Calculate statistics
        total_size = sum(note.file_size or 0 for note in notes)
        all_tags = set()
        for note in notes:
            all_tags.update(note.tags)
        
        # Find date range
        dates = [note.date_key for note in notes]
        min_date = min(dates)[:8] if dates else None
        max_date = max(dates)[:8] if dates else None
        
        return {
            'total_notes': len(notes),
            'total_size': total_size,
            'unique_tags': len(all_tags),
            'date_range': f"{min_date} to {max_date}" if min_date and max_date else None
        }
    
    def rebuild_index(self, notes_dir: str = None) -> int:
        """Rebuild the entire index from markdown files.
        
        Args:
            notes_dir: Directory containing markdown files
            
        Returns:
            Number of notes indexed
        """
        if notes_dir is None:
            notes_dir = self.config.get_notes_directory()
        
        logger.info(f"Rebuilding index from {notes_dir}")
        
        # Clear existing index
        with FileLock(self.lock_file):
            with open(self.index_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=self._get_fieldnames())
                writer.writeheader()
        
        # Find all markdown files
        indexed_count = 0
        for file_path in Path(notes_dir).glob("*.md"):
            if file_path.name.startswith("."):
                continue  # Skip hidden files
            
            try:
                note = Note.from_file(str(file_path))
                self.add_note(note)
                indexed_count += 1
            except Exception as e:
                logger.error(f"Error indexing file {file_path}: {e}")
        
        logger.info(f"Rebuilt index with {indexed_count} notes")
        return indexed_count
    
    def _write_all_notes(self, notes: List[Note]) -> None:
        """Write all notes to the index file.
        
        Args:
            notes: List of notes to write
        """
        with open(self.index_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self._get_fieldnames())
            writer.writeheader()
            
            for note in notes:
                writer.writerow(self._note_to_row(note))
    
    def validate_index(self) -> Dict[str, Any]:
        """Validate the index for consistency.
        
        Returns:
            Dictionary with validation results
        """
        results = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'orphaned_files': [],
            'missing_files': []
        }
        
        notes = self.get_all_notes()
        notes_dir = self.config.get_notes_directory()
        
        # Check for missing files
        for note in notes:
            if note.file_path and not os.path.exists(note.file_path):
                results['missing_files'].append(note.ulid)
                results['warnings'].append(f"Missing file for note {note.ulid}: {note.file_path}")
        
        # Check for orphaned files (files not in index)
        indexed_files = {note.file_path for note in notes if note.file_path}
        
        for file_path in Path(notes_dir).glob("*.md"):
            if file_path.name.startswith("."):
                continue
            
            full_path = str(file_path)
            if full_path not in indexed_files:
                results['orphaned_files'].append(full_path)
                results['warnings'].append(f"Orphaned file not in index: {full_path}")
        
        # Set validity
        if results['missing_files']:
            results['valid'] = False
            results['errors'].append(f"{len(results['missing_files'])} notes have missing files")
        
        return results
