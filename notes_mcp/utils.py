"""
Utility functions for Notes MCP server.
"""

import os
import re
import hashlib
import unicodedata
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional
import ulid
import logging

logger = logging.getLogger(__name__)


def generate_ulid() -> str:
    """Generate a new ULID.
    
    Returns:
        ULID string
    """
    return str(ulid.ULID())


def format_timestamp(date: Optional[datetime] = None) -> str:
    """Format datetime to YYYYMMDDHHmmss string.
    
    Args:
        date: Datetime to format. If None, uses current time.
        
    Returns:
        Formatted timestamp string
    """
    if date is None:
        date = datetime.now()
    return date.strftime("%Y%m%d%H%M%S")


def parse_timestamp(timestamp_str: str) -> datetime:
    """Parse YYYYMMDDHHmmss string to datetime.
    
    Args:
        timestamp_str: Timestamp string in YYYYMMDDHHmmss format
        
    Returns:
        Parsed datetime
        
    Raises:
        ValueError: If timestamp format is invalid
    """
    try:
        return datetime.strptime(timestamp_str, "%Y%m%d%H%M%S")
    except ValueError as e:
        raise ValueError(f"Invalid timestamp format: {timestamp_str}. Expected YYYYMMDDHHmmss") from e


def sanitize_filename(name: str) -> str:
    """Sanitize filename to be URL-safe.
    
    Args:
        name: Original filename
        
    Returns:
        Sanitized filename
    """
    if not name:
        return "untitled"
    
    # Normalize unicode characters
    name = unicodedata.normalize('NFKD', name)
    
    # Replace special characters with spaces, then replace spaces with underscores
    name = re.sub(r'[^\w\s-]', '', name)
    name = re.sub(r'[-\s]+', '_', name)
    
    # Remove leading/trailing underscores and convert to lowercase
    name = name.strip('_').lower()
    
    # Limit length
    if len(name) > 50:
        name = name[:50].rstrip('_')
    
    # Ensure non-empty
    if not name:
        name = "untitled"
    
    return name


def validate_path(path: str, base_dir: str) -> bool:
    """Validate that path is within base directory.
    
    Args:
        path: Path to validate
        base_dir: Base directory that path should be within
        
    Returns:
        True if path is safe, False otherwise
    """
    try:
        # Resolve absolute paths
        abs_path = os.path.abspath(path)
        abs_base = os.path.abspath(base_dir)
        
        # Check if path is within base directory
        return abs_path.startswith(abs_base + os.sep) or abs_path == abs_base
    except Exception:
        return False


def calculate_file_hash(file_path: str) -> str:
    """Calculate SHA-256 hash of file.
    
    Args:
        file_path: Path to file
        
    Returns:
        Hexadecimal hash string
        
    Raises:
        FileNotFoundError: If file doesn't exist
        IOError: If file can't be read
    """
    hash_sha256 = hashlib.sha256()
    
    try:
        with open(file_path, 'rb') as f:
            # Read file in chunks to handle large files
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    except FileNotFoundError:
        raise FileNotFoundError(f"File not found: {file_path}")
    except IOError as e:
        raise IOError(f"Failed to read file {file_path}: {e}")


def extract_friendly_name(title: str) -> str:
    """Extract friendly name from title.
    
    Args:
        title: Note title
        
    Returns:
        Friendly name suitable for filename
    """
    if not title:
        return "untitled"
    
    # Remove markdown formatting
    title = re.sub(r'[#*_`]', '', title)
    
    # Split on common separators and take first meaningful part
    parts = re.split(r'[:|—-]', title)
    friendly_name = parts[0].strip()
    
    return sanitize_filename(friendly_name)


def clean_text_for_analysis(text: str) -> str:
    """Clean text for NLP analysis.
    
    Args:
        text: Raw text
        
    Returns:
        Cleaned text
    """
    if not text:
        return ""
    
    # Remove markdown formatting
    text = re.sub(r'[#*_`\[\](){}]', ' ', text)
    
    # Remove URLs
    text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', ' ', text)
    
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text)
    
    return text.strip()


def get_file_size(file_path: str) -> int:
    """Get file size in bytes.
    
    Args:
        file_path: Path to file
        
    Returns:
        File size in bytes
        
    Raises:
        FileNotFoundError: If file doesn't exist
    """
    try:
        return os.path.getsize(file_path)
    except FileNotFoundError:
        raise FileNotFoundError(f"File not found: {file_path}")


def ensure_directory(path: str) -> None:
    """Ensure directory exists, create if necessary.
    
    Args:
        path: Directory path to create
    """
    os.makedirs(path, exist_ok=True)


def is_valid_ulid(ulid_str: str) -> bool:
    """Check if string is a valid ULID.
    
    Args:
        ulid_str: String to validate
        
    Returns:
        True if valid ULID, False otherwise
    """
    try:
        # Try to create ULID from string - this validates format
        ulid.ULID.from_str(ulid_str)
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def format_iso_timestamp(dt: datetime, format_type: str = "iso") -> str:
    """Format datetime to ISO timestamp.
    
    Args:
        dt: Datetime object
        format_type: Type of format ("iso" or "date_key")
        
    Returns:
        Formatted timestamp string
    """
    if format_type == "date_key":
        return dt.strftime("%Y%m%d%H%M%S")
    else:
        return dt.isoformat() + "Z"


def parse_iso_timestamp(timestamp_str: str) -> datetime:
    """Parse ISO 8601 timestamp string.

    Args:
        timestamp_str: ISO 8601 timestamp

    Returns:
        Parsed datetime

    Raises:
        ValueError: If timestamp format is invalid
    """
    try:
        # Handle 'Z' timezone indicator
        if timestamp_str.endswith('Z'):
            timestamp_str = timestamp_str[:-1] + '+00:00'
        return datetime.fromisoformat(timestamp_str)
    except ValueError as e:
        raise ValueError(f"Invalid ISO timestamp format: {timestamp_str}") from e


def detect_git_remote_url(path: str = None) -> Optional[str]:
    """Detect GitHub repository URL from git remote in the given directory.

    Args:
        path: Directory to check for git remote. If None, uses current directory.

    Returns:
        HTTPS URL of the git remote origin, or None if not available
    """
    try:
        cwd = path or os.getcwd()

        # Get the remote URL
        result = subprocess.run(
            ['git', '-C', cwd, 'remote', 'get-url', 'origin'],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode != 0:
            return None

        url = result.stdout.strip()
        if not url:
            return None

        # Convert SSH URL to HTTPS
        if url.startswith('git@'):
            # Convert git@github.com:user/repo.git to https://github.com/user/repo
            url = re.sub(r'^git@([^:]+):(.+)\.git$', r'https://\1/\2', url)

        # Strip trailing .git if present
        if url.endswith('.git'):
            url = url[:-4]

        return url
    except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
        # Not a git repo, git not installed, or other error
        return None
