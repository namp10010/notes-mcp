#!/usr/bin/env python3
"""
Custom configuration example for Notes MCP.

This example demonstrates:
- Creating custom configuration
- Using environment variables
- Configuration file handling
- Overriding default settings
"""

import os
import tempfile
from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager
from notes_mcp.search_engine import SearchEngine


def main():
    print("=== Custom Configuration Examples ===\n")

    # 1. Default configuration
    print("1. Default configuration...")
    config = Config()
    print(f"   Notes directory: {config.get_notes_directory()}")
    print(f"   Max file size: {config.get('notes', 'max_file_size')} bytes")
    print(f"   Max search results: {config.get('search', 'max_results')}")
    print(f"   Fuzzy threshold: {config.get('search', 'fuzzy_threshold')}")

    # 2. Programmatic configuration
    print("\n2. Programmatic configuration...")
    with tempfile.TemporaryDirectory() as temp_dir:
        config = Config()
        config.set("notes", "directory", temp_dir)
        config.set("notes", "max_file_size", 5242880)  # 5MB
        config.set("search", "max_results", 100)
        config.set("search", "fuzzy_threshold", 0.7)

        print(f"   Notes directory: {config.get_notes_directory()}")
        print(f"   Max file size: {config.get('notes', 'max_file_size')} bytes")
        print(f"   Max search results: {config.get('search', 'max_results')}")
        print(f"   Fuzzy threshold: {config.get('search', 'fuzzy_threshold')}")

        # Create note manager with custom config
        note_manager = NoteManager(config)
        search_engine = SearchEngine(note_manager, config)

        # Create a test note
        note = note_manager.create_note(
            title="Config Test",
            content="Testing custom configuration.",
            tags=["test"]
        )
        print(f"\n   Created note in: {note.file_path}")

    # 3. Configuration file example
    print("\n3. Configuration file format...")
    config_content = """
# Notes MCP Configuration File
# Save as .notes_config.yaml in your home directory or project root

notes:
  # Directory where notes are stored
  directory: "~/notes"

  # Maximum file size in bytes (10MB default)
  max_file_size: 10485760

  # Automatically rebuild index on startup
  auto_rebuild_index: true

  # Index rebuild interval in seconds (1 hour)
  index_rebuild_interval: 3600

search:
  # Maximum number of search results
  max_results: 50

  # Fuzzy matching threshold (0.0 to 1.0)
  # Higher values require closer matches
  fuzzy_threshold: 0.8

  # Custom stop words file (optional)
  stop_words_file: "stopwords.txt"

security:
  # Validate file paths to prevent directory traversal
  validate_paths: true

  # Sanitise user input
  sanitize_input: true
"""
    print(config_content)

    # 4. Environment variables
    print("4. Environment variable overrides...")
    print("   Set these environment variables to override config file:")
    print("   - NOTES_DIR: Override notes directory")
    print("   - NOTES_MAX_FILE_SIZE: Override max file size")
    print("   - SEARCH_MAX_RESULTS: Override max search results")
    print("   - SEARCH_FUZZY_THRESHOLD: Override fuzzy threshold")

    print("\n   Example:")
    print('   export NOTES_DIR="~/my-notes"')
    print('   export SEARCH_MAX_RESULTS=100')
    print('   export SEARCH_FUZZY_THRESHOLD=0.7')

    # 5. Configuration from file
    print("\n5. Loading configuration from file...")
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = os.path.join(temp_dir, "test_config.yaml")
        notes_dir = os.path.join(temp_dir, "notes")
        os.makedirs(notes_dir)

        # Write config file
        with open(config_path, 'w') as f:
            f.write(f"""notes:
  directory: "{notes_dir}"
  max_file_size: 1048576

search:
  max_results: 25
  fuzzy_threshold: 0.9
""")

        # Load config from file
        config = Config(config_path)
        print(f"   Loaded from: {config_path}")
        print(f"   Notes directory: {config.get_notes_directory()}")
        print(f"   Max file size: {config.get('notes', 'max_file_size')} bytes")
        print(f"   Max search results: {config.get('search', 'max_results')}")
        print(f"   Fuzzy threshold: {config.get('search', 'fuzzy_threshold')}")

    # 6. Configuration precedence
    print("\n6. Configuration precedence (highest to lowest):")
    print("   1. Environment variables")
    print("   2. Configuration file specified via --config")
    print("   3. .notes_config.yaml in current directory")
    print("   4. .notes_config.yaml in home directory")
    print("   5. Default values")

    # 7. Validating configuration
    print("\n7. Configuration validation...")
    with tempfile.TemporaryDirectory() as temp_dir:
        config = Config()
        config.set("notes", "directory", temp_dir)

        # Check if notes directory exists
        notes_dir = config.get_notes_directory()
        exists = os.path.exists(notes_dir)
        print(f"   Notes directory exists: {exists}")

        # Validate max file size is reasonable
        max_size = config.get("notes", "max_file_size")
        print(f"   Max file size: {max_size / 1024 / 1024:.1f} MB")

        # Validate fuzzy threshold is in range
        threshold = config.get("search", "fuzzy_threshold")
        valid_threshold = 0.0 <= threshold <= 1.0
        print(f"   Fuzzy threshold valid: {valid_threshold}")

    print("\n=== Example complete ===")


if __name__ == "__main__":
    main()
