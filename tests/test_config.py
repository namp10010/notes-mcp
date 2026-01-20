"""Tests for configuration management."""

import os
import tempfile
import pytest
from pathlib import Path
import yaml

from notes_mcp.config import Config


@pytest.fixture(autouse=True)
def clean_environment():
    """Clean environment variables before and after each test."""
    env_vars = ["SEARCH_MAX_RESULTS", "NOTES_MAX_FILE_SIZE", "NOTES_DIR", "SEARCH_FUZZY_THRESHOLD"]
    
    # Clean before test
    for var in env_vars:
        os.environ.pop(var, None)
    
    yield
    
    # Clean after test
    for var in env_vars:
        os.environ.pop(var, None)


class TestConfig:
    """Test configuration management."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = Config()
        
        assert config.get("notes", "directory") == "~/notes"
        assert config.get("notes", "max_file_size") == 10485760
        assert config.get("search", "max_results") == 50
        assert config.get("search", "fuzzy_threshold") == 0.8
        assert config.get("security", "validate_paths") is True
    
    def test_config_file_loading(self):
        """Test loading configuration from file."""
        config_data = {
            "notes": {
                "directory": "/tmp/test_notes",
                "max_file_size": 5242880,
            },
            "search": {
                "max_results": 100,
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            config = Config(config_path)
            
            assert config.get("notes", "directory") == "/tmp/test_notes"
            assert config.get("notes", "max_file_size") == 5242880
            assert config.get("search", "max_results") == 100
            # Should keep default for unspecified values
            assert config.get("search", "fuzzy_threshold") == 0.8
        finally:
            os.unlink(config_path)
    
    def test_environment_variable_override(self):
        """Test environment variable overrides."""
        os.environ["NOTES_DIR"] = "/tmp/env_notes"
        os.environ["NOTES_MAX_FILE_SIZE"] = "2097152"
        os.environ["SEARCH_MAX_RESULTS"] = "25"
        os.environ["SEARCH_FUZZY_THRESHOLD"] = "0.9"
        
        try:
            config = Config()
            
            assert config.get("notes", "directory") == "/tmp/env_notes"
            assert config.get("notes", "max_file_size") == 2097152
            assert config.get("search", "max_results") == 25
            assert config.get("search", "fuzzy_threshold") == 0.9
        finally:
            # Clean up environment variables
            for var in ["NOTES_DIR", "NOTES_MAX_FILE_SIZE", "SEARCH_MAX_RESULTS", "SEARCH_FUZZY_THRESHOLD"]:
                os.environ.pop(var, None)
    
    def test_get_notes_directory(self):
        """Test notes directory creation and expansion."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_dir = os.path.join(temp_dir, "test_notes")
            config_data = {"notes": {"directory": test_dir}}
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config_data, f)
                config_path = f.name
            
            try:
                config = Config(config_path)
                notes_dir = config.get_notes_directory()
                
                assert notes_dir == test_dir
                assert os.path.exists(notes_dir)
                assert os.path.isdir(notes_dir)
            finally:
                os.unlink(config_path)
    
    def test_config_validation(self):
        """Test configuration validation."""
        # Test invalid max_file_size
        config_data = {"notes": {"max_file_size": -1}}
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            with pytest.raises(ValueError, match="max_file_size must be positive"):
                Config(config_path)
        finally:
            os.unlink(config_path)
        
        # Test invalid fuzzy_threshold
        config_data = {"search": {"fuzzy_threshold": 1.5}}
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            with pytest.raises(ValueError):
                Config(config_path)
        finally:
            os.unlink(config_path)
    
    def test_config_set_and_save(self):
        """Test setting and saving configuration."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            config_path = f.name
        
        try:
            config = Config()
            config.set("notes", "max_file_size", 1000000)  # Valid positive value
            config.set("search", "max_results", 75)
            
            assert config.get("notes", "max_file_size") == 1000000
            assert config.get("search", "max_results") == 75
            
            config.save(config_path)
            
            # Load saved config
            new_config = Config(config_path)
            assert new_config.get("notes", "max_file_size") == 1000000
            assert new_config.get("search", "max_results") == 75
        finally:
            os.unlink(config_path)
    
    def test_config_merge(self):
        """Test configuration merging."""
        config_data = {
            "notes": {
                "directory": "/tmp/test_notes",
                "max_file_size": 1000000,
            },
            "search": {
                "fuzzy_threshold": 0.7,
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_path = f.name
        
        try:
            config = Config(config_path)
            
            # Should merge with defaults
            assert config.get("notes", "max_file_size") == 1000000  # Override
            # Note: directory gets expanded by get_notes_directory(), not by get()
            assert os.path.basename(config.get("notes", "directory")) == "test_notes"  # Override
            assert config.get("search", "fuzzy_threshold") == 0.7  # Override
            assert config.get("search", "max_results") == 50  # Default
        finally:
            os.unlink(config_path)
