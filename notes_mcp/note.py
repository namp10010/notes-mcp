"""
Note management for Notes MCP server.
"""

import os
import csv
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
import frontmatter
import logging

from .config import Config
from .utils import (
    generate_ulid, format_iso_timestamp, parse_iso_timestamp,
    sanitize_filename, calculate_file_hash, get_file_size,
    extract_friendly_name, clean_text_for_analysis, detect_git_remote_url
)

logger = logging.getLogger(__name__)


class Note:
    """Represents a single note with metadata and content."""
    
    def __init__(self, ulid: str, date_key: str, friendly_name: str,
                 title: str, content: str, tags: List[str] = None,
                 file_path: str = None, created_at: str = None,
                 updated_at: str = None, last_accessed: str = None,
                 file_size: int = None, checksum: str = None,
                 source_dir: str = None, source_repo: str = None,
                 replaced_by: str = None):
        """Initialize a note.

        Args:
            ulid: Unique identifier
            date_key: Date and time key (YYYYMMDDHHmmss)
            friendly_name: Sanitized filename-friendly name
            title: Note title
            content: Note content (markdown)
            tags: List of tags
            file_path: Path to the note file
            created_at: ISO timestamp of creation
            updated_at: ISO timestamp of last update
            last_accessed: ISO timestamp of last access
            file_size: Size of the note file in bytes
            checksum: SHA-256 checksum of the file
            source_dir: Working directory where note was created
            source_repo: Git repository URL where note was created
            replaced_by: ULID of the note that replaced this one (for archival)
        """
        self.ulid = ulid
        self.date_key = date_key
        self.friendly_name = friendly_name
        self.title = title
        self.content = content
        self.tags = tags or []
        self.file_path = file_path
        self.created_at = created_at or format_iso_timestamp(datetime.now())
        self.updated_at = updated_at or self.created_at
        self.last_accessed = last_accessed or self.created_at
        self.file_size = file_size
        self.checksum = checksum
        self.source_dir = source_dir
        self.source_repo = source_repo
        self.replaced_by = replaced_by
        
        # Cached values for search (used when loaded from index)
        self._cached_summary = None
        self._cached_frequent_words = None
    
    @classmethod
    def from_content(cls, title: str, content: str, tags: List[str] = None,
                    config: Config = None, source_dir: str = None,
                    source_repo: str = None) -> 'Note':
        """Create a new note from content.

        Args:
            title: Note title
            content: Note content
            tags: List of tags
            config: Configuration object
            source_dir: Working directory where note was created (auto-detected if None)
            source_repo: Git repository URL (auto-detected if None)

        Returns:
            New Note instance
        """
        if config is None:
            config = Config()

        # Auto-detect source info if not provided
        if source_dir is None:
            source_dir = os.getcwd()
        if source_repo is None:
            source_repo = detect_git_remote_url(source_dir)

        # Generate identifiers
        ulid = generate_ulid()
        now = datetime.now()
        date_key = format_iso_timestamp(now, format_type="date_key")
        friendly_name = sanitize_filename(extract_friendly_name(title))

        return cls(
            ulid=ulid,
            date_key=date_key,
            friendly_name=friendly_name,
            title=title,
            content=content,
            tags=tags or [],
            source_dir=source_dir,
            source_repo=source_repo
        )
    
    @classmethod
    def from_file(cls, file_path: str) -> 'Note':
        """Load a note from a markdown file.
        
        Args:
            file_path: Path to the markdown file
            
        Returns:
            Note instance loaded from file
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is invalid
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Note file not found: {file_path}")
        
        # Parse frontmatter
        with open(file_path, 'r', encoding='utf-8') as f:
            post = frontmatter.load(f)
        
        # Extract metadata
        metadata = post.metadata
        
        # Parse filename to extract ULID and date_key
        filename = os.path.basename(file_path)
        ulid, date_key, friendly_name = cls._parse_filename(filename)
        
        # Calculate file metadata
        file_size = get_file_size(file_path)
        checksum = calculate_file_hash(file_path)
        
        return cls(
            ulid=ulid,
            date_key=date_key,
            friendly_name=friendly_name,
            title=metadata.get('title', friendly_name.replace('_', ' ').title()),
            content=post.content,
            tags=metadata.get('tags', []),
            file_path=file_path,
            created_at=metadata.get('created_at', format_iso_timestamp(datetime.fromtimestamp(os.path.getctime(file_path)))),
            updated_at=metadata.get('updated_at', format_iso_timestamp(datetime.fromtimestamp(os.path.getmtime(file_path)))),
            last_accessed=metadata.get('last_accessed', format_iso_timestamp(datetime.now())),
            file_size=file_size,
            checksum=checksum,
            source_dir=metadata.get('source_dir'),
            source_repo=metadata.get('source_repo'),
            replaced_by=metadata.get('replaced_by')
        )
    
    @staticmethod
    def _parse_filename(filename: str) -> tuple[str, str, str]:
        """Parse filename to extract ULID, date_key, and friendly_name.
        
        Args:
            filename: Filename in format <ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md
            
        Returns:
            Tuple of (ulid, date_key, friendly_name)
            
        Raises:
            ValueError: If filename format is invalid
        """
        if not filename.endswith('.md'):
            raise ValueError(f"Invalid file extension: {filename}")
        
        base_name = filename[:-3]  # Remove .md
        
        # Split by underscores (limit to 3 parts max)
        parts = base_name.split('_', 2)
        if len(parts) < 3:
            raise ValueError(f"Invalid filename format: {filename}")
        
        ulid, date_key, friendly_name = parts
        
        # Validate ULID
        from .utils import is_valid_ulid
        if not is_valid_ulid(ulid):
            raise ValueError(f"Invalid ULID in filename: {ulid}")
        
        # Validate date_key format
        if len(date_key) != 14 or not date_key.isdigit():
            raise ValueError(f"Invalid date_key format: {date_key}")
        
        return ulid, date_key, friendly_name
    
    def get_filename(self) -> str:
        """Generate the filename for this note.
        
        Returns:
            Filename in format <ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md
        """
        return f"{self.ulid}_{self.date_key}_{self.friendly_name}.md"
    
    def get_full_path(self, config: Config = None) -> str:
        """Get the full file path for this note.
        
        Args:
            config: Configuration object
            
        Returns:
            Full path to the note file
        """
        if config is None:
            config = Config()
        
        notes_dir = config.get_notes_directory()
        return os.path.join(notes_dir, self.get_filename())
    
    def save(self, config: Config = None) -> str:
        """Save the note to disk.
        
        Args:
            config: Configuration object
            
        Returns:
            Path to the saved file
            
        Raises:
            ValueError: If content is too large
        """
        if config is None:
            config = Config()
        
        # Validate content size
        max_size = config.get("notes", "max_file_size")
        if len(self.content.encode('utf-8')) > max_size:
            raise ValueError(f"Content too large: {len(self.content)} bytes (max: {max_size})")
        
        # Ensure notes directory exists
        notes_dir = config.get_notes_directory()
        ensure_directory(notes_dir)
        
        # Generate file path (use existing if set, otherwise generate)
        if self.file_path:
            file_path = self.file_path
        else:
            file_path = self.get_full_path(config)
        
        # Create frontmatter metadata
        metadata = {
            'ulid': self.ulid,
            'date_key': self.date_key,
            'title': self.title,
            'tags': self.tags,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'last_accessed': format_iso_timestamp(datetime.now())
        }

        # Add optional source metadata
        if self.source_dir:
            metadata['source_dir'] = self.source_dir
        if self.source_repo:
            metadata['source_repo'] = self.source_repo
        
        # Add replaced_by if set
        if self.replaced_by:
            metadata['replaced_by'] = self.replaced_by
        
        # Write file with frontmatter
        post = frontmatter.Post(self.content, **metadata)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(frontmatter.dumps(post))
        
        # Update file metadata
        self.file_path = file_path
        self.file_size = get_file_size(file_path)
        self.checksum = calculate_file_hash(file_path)
        
        logger.info(f"Saved note: {file_path}")
        return file_path
    
    def update_content(self, new_content: str, new_title: str = None) -> None:
        """Update the note content and metadata.
        
        Args:
            new_content: New content for the note
            new_title: New title (optional)
        """
        self.content = new_content
        if new_title:
            self.title = new_title
            self.friendly_name = sanitize_filename(extract_friendly_name(new_title))
        
        self.updated_at = format_iso_timestamp(datetime.now())
        self.last_accessed = self.updated_at
    
    def add_tag(self, tag: str) -> None:
        """Add a tag to the note.
        
        Args:
            tag: Tag to add
        """
        if tag and tag not in self.tags:
            self.tags.append(tag)
            self.updated_at = format_iso_timestamp(datetime.now())
    
    def remove_tag(self, tag: str) -> None:
        """Remove a tag from the note.
        
        Args:
            tag: Tag to remove
        """
        if tag in self.tags:
            self.tags.remove(tag)
            self.updated_at = format_iso_timestamp(datetime.now())
    
    def get_summary(self, max_sentences: int = 2) -> str:
        """Generate a summary of the note content.
        
        Args:
            max_sentences: Maximum number of sentences in summary
            
        Returns:
            Summary string
        """
        # Use cached summary if available (from index)
        if self._cached_summary is not None:
            return self._cached_summary
        
        # Simple sentence-based summary
        sentences = self.content.split('. ')
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if len(sentences) <= max_sentences:
            summary = '. '.join(sentences)
        else:
            summary = '. '.join(sentences[:max_sentences]) + '...'
        
        return summary
    
    def get_frequent_words(self, top_n: int = 10) -> List[str]:
        """Get the most frequent words in the note.
        
        Args:
            top_n: Number of top words to return
            
        Returns:
            List of frequent words with counts
        """
        # Use cached frequent words if available (from index)
        if self._cached_frequent_words is not None:
            return self._cached_frequent_words[:top_n]
        
        # Clean text for analysis
        clean_text = clean_text_for_analysis(self.content)
        words = clean_text.split()
        
        # Count word frequency
        word_freq = {}
        for word in words:
            if len(word) > 2:  # Skip very short words
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Sort by frequency and return top words
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [f"{word}:{count}" for word, count in sorted_words[:top_n]]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert note to dictionary representation.

        Returns:
            Dictionary with note data
        """
        return {
            'ulid': self.ulid,
            'date_key': self.date_key,
            'friendly_name': self.friendly_name,
            'title': self.title,
            'content': self.content,
            'tags': self.tags,
            'file_path': self.file_path,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'last_accessed': self.last_accessed,
            'file_size': self.file_size,
            'checksum': self.checksum,
            'source_dir': self.source_dir,
            'source_repo': self.source_repo,
            'replaced_by': self.replaced_by
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Note':
        """Create note from dictionary.
        
        Args:
            data: Dictionary with note data
            
        Returns:
            Note instance
        """
        return cls(**data)


def ensure_directory(path: str) -> None:
    """Ensure directory exists, create if necessary.
    
    Args:
        path: Directory path to create
    """
    os.makedirs(path, exist_ok=True)
