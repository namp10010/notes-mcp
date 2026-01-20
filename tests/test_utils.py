"""Tests for utility functions."""

import os
import tempfile
import pytest
from datetime import datetime
from pathlib import Path

from notes_mcp.utils import (
    generate_ulid,
    format_timestamp,
    parse_timestamp,
    sanitize_filename,
    validate_path,
    calculate_file_hash,
    extract_friendly_name,
    clean_text_for_analysis,
    get_file_size,
    ensure_directory_exists,
    is_valid_ulid,
    format_iso_timestamp,
    parse_iso_timestamp,
)


class TestUtils:
    """Test utility functions."""
    
    def test_generate_ulid(self):
        """Test ULID generation."""
        ulid1 = generate_ulid()
        ulid2 = generate_ulid()
        
        assert isinstance(ulid1, str)
        assert isinstance(ulid2, str)
        assert len(ulid1) == 26
        assert len(ulid2) == 26
        assert ulid1 != ulid2  # Should be unique
        assert is_valid_ulid(ulid1)
        assert is_valid_ulid(ulid2)
    
    def test_format_timestamp(self):
        """Test timestamp formatting."""
        dt = datetime(2026, 1, 20, 14, 30, 0)
        timestamp = format_timestamp(dt)
        
        assert timestamp == "20260120143000"
        assert len(timestamp) == 14
        
        # Test with current time
        current = format_timestamp()
        assert len(current) == 14
        assert current.isdigit()
    
    def test_parse_timestamp(self):
        """Test timestamp parsing."""
        timestamp_str = "20260120143000"
        dt = parse_timestamp(timestamp_str)
        
        assert dt.year == 2026
        assert dt.month == 1
        assert dt.day == 20
        assert dt.hour == 14
        assert dt.minute == 30
        assert dt.second == 0
        
        # Test invalid format
        with pytest.raises(ValueError, match="Invalid timestamp format"):
            parse_timestamp("invalid")
        with pytest.raises(ValueError, match="Invalid timestamp format"):
            parse_timestamp("2026-01-20")
    
    def test_sanitize_filename(self):
        """Test filename sanitization."""
        # Test normal filename
        assert sanitize_filename("meeting notes") == "meeting_notes"
        assert sanitize_filename("Project_Documentation") == "project_documentation"
        
        # Test special characters
        assert sanitize_filename("Meeting @ 3pm!") == "meeting_3pm"
        assert sanitize_filename("File#Name*With[Special]Chars") == "filenamewithspecialchars"
        
        # Test unicode
        assert sanitize_filename("Café Notes") == "cafe_notes"
        # Chinese characters might be preserved depending on normalization
        chinese_result = sanitize_filename("测试文件")
        assert len(chinese_result) > 0  # Just ensure it's not empty
        
        # Test edge cases
        assert sanitize_filename("") == "untitled"
        assert sanitize_filename("___") == "untitled"
        assert sanitize_filename("   ") == "untitled"
        
        # Test long filename
        long_name = "a" * 60
        result = sanitize_filename(long_name)
        assert len(result) <= 50
        assert result.endswith("a")
    
    def test_validate_path(self):
        """Test path validation."""
        with tempfile.TemporaryDirectory() as temp_dir:
            safe_path = os.path.join(temp_dir, "safe_file.txt")
            unsafe_path = "../../../etc/passwd"
            
            # Test safe path
            assert validate_path(safe_path, temp_dir) is True
            
            # Test unsafe path
            assert validate_path(unsafe_path, temp_dir) is False
            
            # Test path traversal
            tricky_path = os.path.join(temp_dir, "..", "outside")
            assert validate_path(tricky_path, temp_dir) is False
    
    def test_calculate_file_hash(self):
        """Test file hash calculation."""
        test_content = "Hello, World!"
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write(test_content)
            file_path = f.name
        
        try:
            hash1 = calculate_file_hash(file_path)
            hash2 = calculate_file_hash(file_path)
            
            assert isinstance(hash1, str)
            assert len(hash1) == 64  # SHA-256 hex length
            assert hash1 == hash2  # Should be consistent
            
            # Verify hash matches expected
            import hashlib
            expected_hash = hashlib.sha256(test_content.encode()).hexdigest()
            assert hash1 == expected_hash
        finally:
            os.unlink(file_path)
        
        # Test non-existent file
        with pytest.raises(FileNotFoundError):
            calculate_file_hash("/non/existent/file.txt")
    
    def test_extract_friendly_name(self):
        """Test friendly name extraction."""
        # Test normal titles
        assert extract_friendly_name("Meeting Notes") == "meeting_notes"
        assert extract_friendly_name("Project Documentation") == "project_documentation"
        
        # Test markdown formatting
        assert extract_friendly_name("# Meeting Notes") == "meeting_notes"
        assert extract_friendly_name("**Important** Document") == "important_document"
        
        # Test separators
        assert extract_friendly_name("Meeting: Project Discussion") == "meeting"
        assert extract_friendly_name("Notes | Meeting Summary") == "notes"
        assert extract_friendly_name("Document — Version 2") == "document"
        
        # Test edge cases
        assert extract_friendly_name("") == "untitled"
        assert extract_friendly_name("#*`") == "untitled"
    
    def test_clean_text_for_analysis(self):
        """Test text cleaning for analysis."""
        # Test markdown removal
        text = "# Title\nSome **bold** text with `code`."
        cleaned = clean_text_for_analysis(text)
        assert "Title" in cleaned
        assert "bold" in cleaned
        assert "code" in cleaned
        assert "#" not in cleaned
        assert "**" not in cleaned
        assert "`" not in cleaned
        
        # Test URL removal
        text = "Check out https://example.com for more info."
        cleaned = clean_text_for_analysis(text)
        assert "https://example.com" not in cleaned
        assert "Check out" in cleaned
        assert "more info" in cleaned
        
        # Test whitespace normalization
        text = "Text    with\t\tmultiple\n\nspaces"
        cleaned = clean_text_for_analysis(text)
        assert "  " not in cleaned
        assert "\t" not in cleaned
        assert "\n" not in cleaned
        
        # Test edge cases
        assert clean_text_for_analysis("") == ""
        assert clean_text_for_analysis(None) == ""
    
    def test_get_file_size(self):
        """Test file size retrieval."""
        test_content = "Hello, World!" * 100  # ~1.3KB
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as f:
            f.write(test_content)
            file_path = f.name
        
        try:
            size = get_file_size(file_path)
            assert isinstance(size, int)
            assert size > 0
            assert size == len(test_content.encode())
        finally:
            os.unlink(file_path)
        
        # Test non-existent file
        with pytest.raises(FileNotFoundError):
            get_file_size("/non/existent/file.txt")
    
    def test_ensure_directory_exists(self):
        """Test directory creation."""
        with tempfile.TemporaryDirectory() as temp_dir:
            new_dir = os.path.join(temp_dir, "new", "nested", "directory")
            
            # Directory shouldn't exist initially
            assert not os.path.exists(new_dir)
            
            # Create directory
            ensure_directory_exists(new_dir)
            
            # Directory should exist now
            assert os.path.exists(new_dir)
            assert os.path.isdir(new_dir)
            
            # Should not raise error if directory already exists
            ensure_directory_exists(new_dir)
    
    def test_is_valid_ulid(self):
        """Test ULID validation."""
        # Test valid ULIDs
        valid_ulid = generate_ulid()
        assert is_valid_ulid(valid_ulid) is True
        # Test with a known valid ULID format
        assert is_valid_ulid("01KFD1M4BNACZRZM5JV66PJ7H8") is True
        
        # Test invalid ULIDs
        assert is_valid_ulid("") is False
        assert is_valid_ulid("invalid") is False
        assert is_valid_ulid("01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2") is False  # Too short
        assert is_valid_ulid("01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I33") is False  # Too long
        assert is_valid_ulid("01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I!") is False  # Invalid character
        assert is_valid_ulid(None) is False
    
    def test_iso_timestamp_functions(self):
        """Test ISO timestamp formatting and parsing."""
        dt = datetime(2026, 1, 20, 14, 30, 0)
        
        # Test formatting
        iso_str = format_iso_timestamp(dt)
        assert iso_str == "2026-01-20T14:30:00Z"
        
        # Test parsing
        parsed_dt = parse_iso_timestamp(iso_str)
        assert parsed_dt.year == 2026
        assert parsed_dt.month == 1
        assert parsed_dt.day == 20
        assert parsed_dt.hour == 14
        assert parsed_dt.minute == 30
        assert parsed_dt.second == 0
        
        # Test invalid ISO format
        with pytest.raises(ValueError):
            parse_iso_timestamp("invalid")
        with pytest.raises(ValueError):
            parse_iso_timestamp("not-a-date")  # Invalid format
