"""
Configuration management for Notes MCP server.
"""

import os
import yaml
import copy
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class Config:
    """Configuration manager for Notes MCP."""
    
    DEFAULT_CONFIG = {
        "notes": {
            "directory": "~/.notes",
            "max_file_size": 10485760,  # 10MB
            "auto_rebuild_index": True,
            "index_rebuild_interval": 3600,  # 1 hour
        },
        "search": {
            "max_results": 50,
            "fuzzy_threshold": 0.8,
            "stop_words_file": "stopwords.txt",
            "enable_semantic": True,
            "semantic_model": "bge-small-en-v1.5",
            "semantic_weight": 0.5,
            "keyword_weight": 0.5,
        },
        "security": {
            "validate_paths": True,
            "sanitize_input": True,
        },
    }
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration.
        
        Args:
            config_path: Path to configuration file. If None, uses default locations.
        """
        self._config = copy.deepcopy(self.DEFAULT_CONFIG)
        self._config_path = config_path or self._find_config_file()
        self._load_config()
        
    def _find_config_file(self) -> Optional[str]:
        """Find configuration file in standard locations."""
        possible_paths = [
            ".notes_config.yaml",
            "~/.notes_config.yaml",
            os.path.expanduser("~/.notes_config.yaml"),
        ]
        
        for path in possible_paths:
            expanded_path = os.path.expanduser(path)
            if os.path.exists(expanded_path):
                return expanded_path
                
        return None
    
    def _load_config(self) -> None:
        """Load configuration from file and environment variables."""
        # Load from file if exists
        if self._config_path and os.path.exists(self._config_path):
            try:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    file_config = yaml.safe_load(f) or {}
                    self._merge_config(self._config, file_config)
                logger.info(f"Loaded configuration from {self._config_path}")
            except Exception as e:
                logger.warning(f"Failed to load config file {self._config_path}: {e}")
        
        # Override with environment variables
        self._load_env_vars()
        
        # Validate configuration
        self._validate_config()
    
    def _merge_config(self, base: Dict[str, Any], override: Dict[str, Any]) -> None:
        """Recursively merge configuration dictionaries."""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value
    
    def _load_env_vars(self) -> None:
        """Load configuration from environment variables."""
        env_mappings = {
            "NOTES_DIR": ("notes", "directory"),
            "NOTES_MAX_FILE_SIZE": ("notes", "max_file_size"),
            "SEARCH_MAX_RESULTS": ("search", "max_results"),
            "SEARCH_FUZZY_THRESHOLD": ("search", "fuzzy_threshold"),
        }
        
        for env_var, (section, key) in env_mappings.items():
            value = os.getenv(env_var)
            if value is not None:
                # Convert to appropriate type
                if key in ["max_file_size", "max_results"]:
                    value = int(value)
                elif key == "fuzzy_threshold":
                    value = float(value)
                    
                self._config[section][key] = value
                logger.debug(f"Set {section}.{key} from environment variable {env_var}")
    
    def _validate_config(self) -> None:
        """Validate configuration values."""
        # Validate notes directory
        notes_dir = self.get_notes_directory()
        if not notes_dir:
            raise ValueError("Notes directory must be specified")
        
        # Validate numeric values
        if self._config["notes"]["max_file_size"] <= 0:
            raise ValueError("max_file_size must be positive")
            
        if self._config["search"]["max_results"] <= 0:
            raise ValueError("max_results must be positive")
            
        if not 0 <= self._config["search"]["fuzzy_threshold"] <= 1:
            raise ValueError("fuzzy_threshold must be between 0 and 1")
    
    def get_notes_directory(self) -> str:
        """Get the notes directory, expanded and validated."""
        directory = self._config["notes"]["directory"]
        expanded_dir = os.path.expanduser(directory)
        
        # Create directory if it doesn't exist
        Path(expanded_dir).mkdir(parents=True, exist_ok=True)
        
        return expanded_dir
    
    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Get a configuration value.
        
        Args:
            section: Configuration section (e.g., 'notes', 'search')
            key: Configuration key within section
            default: Default value if not found
            
        Returns:
            Configuration value
        """
        return self._config.get(section, {}).get(key, default)
    
    def set(self, section: str, key: str, value: Any) -> None:
        """Set a configuration value.
        
        Args:
            section: Configuration section
            key: Configuration key
            value: Value to set
        """
        if section not in self._config:
            self._config[section] = {}
        self._config[section][key] = value
    
    def save(self, path: Optional[str] = None) -> None:
        """Save configuration to file.
        
        Args:
            path: Path to save configuration. If None, uses current config path.
        """
        save_path = path or self._config_path
        if not save_path:
            raise ValueError("No configuration path specified")
        
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(self._config, f, default_flow_style=False, indent=2)
            logger.info(f"Saved configuration to {save_path}")
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")
            raise
    
    def __repr__(self) -> str:
        """String representation of config."""
        return f"Config(config_path={self._config_path})"
