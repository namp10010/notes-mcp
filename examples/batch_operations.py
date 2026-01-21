#!/usr/bin/env python3
"""
Batch operations example for Notes MCP.

This example demonstrates:
- Bulk note creation
- Index rebuild and validation
- Exporting and importing notes
- Batch updates
- Statistics and reporting
"""

import os
import tempfile
from datetime import datetime
from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager
from notes_mcp.note import Note


def main():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Initialise
        config = Config()
        config.set("notes", "directory", temp_dir)
        note_manager = NoteManager(config)

        print("=== Batch Operations Examples ===\n")

        # 1. Bulk note creation
        print("1. Bulk note creation...")
        topics = [
            ("Python Basics", "python", "Introduction to Python programming"),
            ("Python Functions", "python", "How to write functions in Python"),
            ("Python Classes", "python", "Object-oriented programming in Python"),
            ("JavaScript Intro", "javascript", "Getting started with JavaScript"),
            ("JavaScript DOM", "javascript", "Manipulating the DOM with JavaScript"),
            ("SQL Fundamentals", "database", "Basic SQL queries and operations"),
            ("Database Design", "database", "Designing efficient database schemas"),
            ("API Design", "backend", "RESTful API design principles"),
            ("Testing Basics", "testing", "Introduction to software testing"),
            ("Git Workflow", "tools", "Using Git for version control"),
        ]

        created_notes = []
        for title, tag, description in topics:
            note = note_manager.create_note(
                title=title,
                content=f"# {title}\n\n{description}\n\n## Key Points\n- Point 1\n- Point 2\n- Point 3",
                tags=[tag, "tutorial"]
            )
            created_notes.append(note)
            print(f"   Created: {title}")

        print(f"\n   Total created: {len(created_notes)} notes")

        # 2. Get statistics
        print("\n2. Collection statistics...")
        stats = note_manager.get_statistics()
        print(f"   Total notes: {stats['total_notes']}")
        print(f"   Total size: {stats['total_size']} bytes")
        print(f"   Unique tags: {stats['unique_tags']}")
        print(f"   Date range: {stats['date_range']}")

        # 3. Tag distribution
        print("\n3. Tag distribution...")
        all_tags = note_manager.get_all_tags()
        tag_counts = {}
        for note in note_manager.find_notes():
            for tag in note.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

        for tag in sorted(tag_counts.keys()):
            print(f"   {tag}: {tag_counts[tag]} notes")

        # 4. Index validation
        print("\n4. Index validation...")
        validation = note_manager.validate_index()
        print(f"   Valid: {validation['valid']}")
        print(f"   Errors: {len(validation['errors'])}")
        print(f"   Missing files: {len(validation['missing_files'])}")
        print(f"   Orphaned files: {len(validation['orphaned_files'])}")

        # 5. Simulate orphaned file (file without index entry)
        print("\n5. Creating orphaned file for demonstration...")
        orphan_note = Note.from_content(
            title="Orphaned Note",
            content="This note is not in the index.",
            tags=["orphan"],
            config=config
        )
        orphan_note.save(config)
        print(f"   Created file: {orphan_note.file_path}")

        # Re-validate
        validation = note_manager.validate_index()
        print(f"   Orphaned files detected: {len(validation['orphaned_files'])}")

        # 6. Rebuild index
        print("\n6. Rebuilding index...")
        count = note_manager.rebuild_index()
        print(f"   Indexed {count} notes")

        # Validate again
        validation = note_manager.validate_index()
        print(f"   Valid after rebuild: {validation['valid']}")
        print(f"   Orphaned files: {len(validation['orphaned_files'])}")

        # 7. Filter and report
        print("\n7. Notes by category report...")
        categories = ["python", "javascript", "database"]
        for category in categories:
            notes = note_manager.find_notes(tags=[category])
            print(f"\n   {category.upper()} ({len(notes)} notes):")
            for note in notes:
                print(f"   - {note.title}")

        # 8. Recent activity report
        print("\n8. Recent activity (last 5 notes)...")
        recent = note_manager.get_recent_notes(limit=5)
        for note in recent:
            print(f"   - {note.title} ({note.updated_at[:10]})")

        # 9. Batch delete (example)
        print("\n9. Batch delete example (deleting 'testing' notes)...")
        testing_notes = note_manager.find_notes(tags=["testing"])
        deleted_count = 0
        for note in testing_notes:
            if note_manager.delete_note(note.ulid):
                deleted_count += 1
                print(f"   Deleted: {note.title}")
        print(f"   Total deleted: {deleted_count}")

        # Final statistics
        print("\n10. Final statistics...")
        stats = note_manager.get_statistics()
        print(f"   Total notes: {stats['total_notes']}")
        print(f"   Total size: {stats['total_size']} bytes")

        print("\n=== Example complete ===")


if __name__ == "__main__":
    main()
