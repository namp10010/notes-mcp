#!/usr/bin/env python3
"""
Basic usage example for Notes MCP.

This example demonstrates:
- Creating notes
- Retrieving notes
- Listing all notes
- Basic search
"""

import tempfile
from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager


def main():
    # Create a temporary directory for this example
    # In production, use the default ~/notes or configure your own path
    with tempfile.TemporaryDirectory() as temp_dir:
        # Initialise configuration
        config = Config()
        config.set("notes", "directory", temp_dir)

        # Create note manager
        note_manager = NoteManager(config)

        print("=== Basic Notes MCP Usage ===\n")

        # 1. Create some notes
        print("1. Creating notes...")

        note1 = note_manager.create_note(
            title="Getting Started with Python",
            content="""# Getting Started with Python

Python is a versatile programming language.

## Key Features
- Easy to learn
- Large ecosystem
- Great for beginners

## Example
```python
print("Hello, World!")
```
""",
            tags=["python", "tutorial", "programming"]
        )
        print(f"   Created: {note1.title} ({note1.ulid})")

        note2 = note_manager.create_note(
            title="Project Meeting Notes",
            content="""# Project Meeting Notes

Date: 2026-01-20

## Attendees
- Alice
- Bob
- Charlie

## Discussion Points
1. Project timeline review
2. Resource allocation
3. Next steps

## Action Items
- [ ] Update documentation
- [ ] Schedule follow-up
""",
            tags=["meeting", "project", "notes"]
        )
        print(f"   Created: {note2.title} ({note2.ulid})")

        note3 = note_manager.create_note(
            title="Quick Reminder",
            content="Remember to review the Python tutorial before the meeting.",
            tags=["reminder"]
        )
        print(f"   Created: {note3.title} ({note3.ulid})")

        # 2. Retrieve a note by ULID
        print("\n2. Retrieving a note...")
        retrieved = note_manager.get_note(note1.ulid)
        if retrieved:
            print(f"   Title: {retrieved.title}")
            print(f"   Tags: {retrieved.tags}")
            print(f"   Content preview: {retrieved.content[:50]}...")

        # 3. List all notes
        print("\n3. Listing all notes...")
        all_notes = note_manager.find_notes()
        for note in all_notes:
            print(f"   - {note.title} [{', '.join(note.tags)}]")

        # 4. Find notes by tags
        print("\n4. Finding notes with 'python' tag...")
        python_notes = note_manager.find_notes(tags=["python"])
        for note in python_notes:
            print(f"   - {note.title}")

        # 5. Search by text
        print("\n5. Searching for 'meeting'...")
        meeting_notes = note_manager.find_notes(query="meeting")
        for note in meeting_notes:
            print(f"   - {note.title}")

        # 6. Get recent notes
        print("\n6. Getting recent notes...")
        recent = note_manager.get_recent_notes(limit=2)
        for note in recent:
            print(f"   - {note.title} (updated: {note.updated_at})")

        # 7. Get all unique tags
        print("\n7. All tags in collection...")
        tags = note_manager.get_all_tags()
        print(f"   Tags: {', '.join(tags)}")

        # 8. Get statistics
        print("\n8. Collection statistics...")
        stats = note_manager.get_statistics()
        print(f"   Total notes: {stats['total_notes']}")
        print(f"   Total size: {stats['total_size']} bytes")
        print(f"   Unique tags: {stats['unique_tags']}")

        print("\n=== Example complete ===")


if __name__ == "__main__":
    main()
