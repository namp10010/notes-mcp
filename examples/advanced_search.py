#!/usr/bin/env python3
"""
Advanced search example for Notes MCP.

This example demonstrates:
- Full-text search with relevance scoring
- Fuzzy matching for typo tolerance
- Searching in specific fields
- Date range filtering
- Tag-based filtering with boosting
- Combined search criteria
"""

import tempfile
from notes_mcp.config import Config
from notes_mcp.note_manager import NoteManager
from notes_mcp.search_engine import SearchEngine, TextAnalyzer


def main():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Initialise
        config = Config()
        config.set("notes", "directory", temp_dir)

        note_manager = NoteManager(config)
        search_engine = SearchEngine(note_manager, config)
        text_analyzer = TextAnalyzer(config)

        print("=== Advanced Search Examples ===\n")

        # Create sample notes
        print("Creating sample notes...")
        notes_data = [
            {
                "title": "Python Machine Learning Guide",
                "content": """# Python Machine Learning Guide

Machine learning with Python using scikit-learn and TensorFlow.

## Topics Covered
- Data preprocessing
- Model training
- Evaluation metrics
- Neural networks

Python makes machine learning accessible to everyone.
""",
                "tags": ["python", "machine-learning", "tutorial", "important"]
            },
            {
                "title": "JavaScript Web Development",
                "content": """# JavaScript Web Development

Modern web development with JavaScript frameworks.

## Frameworks
- React
- Vue.js
- Angular

Building interactive user interfaces.
""",
                "tags": ["javascript", "web", "frontend"]
            },
            {
                "title": "Database Design Patterns",
                "content": """# Database Design Patterns

Best practices for database schema design.

## Patterns
- Normalisation
- Indexing strategies
- Query optimisation

Essential for scalable applications.
""",
                "tags": ["database", "architecture", "important"]
            },
            {
                "title": "Python Data Analysis",
                "content": """# Python Data Analysis

Data analysis with pandas and numpy.

## Key Libraries
- pandas for data manipulation
- numpy for numerical computing
- matplotlib for visualisation

Python is excellent for data science.
""",
                "tags": ["python", "data-science", "analysis"]
            },
        ]

        for data in notes_data:
            note = note_manager.create_note(**data)
            print(f"  Created: {note.title}")

        # 1. Basic full-text search
        print("\n1. Full-text search for 'Python'...")
        results = search_engine.search_notes("Python", fuzzy=False)
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")
            print(f"         Matched in: {r.matched_fields}")

        # 2. Fuzzy search (typo tolerance)
        print("\n2. Fuzzy search for 'machin lerning' (with typos)...")
        results = search_engine.search_notes("machin lerning", fuzzy=True)
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")

        # 3. Search in specific fields
        print("\n3. Search 'Python' in title only...")
        results = search_engine.search_notes("Python", search_in=["title"])
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")

        print("\n   Search 'Python' in tags only...")
        results = search_engine.search_notes("python", search_in=["tags"])
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")

        # 4. Find by tags
        print("\n4. Find notes with 'python' tag...")
        notes = search_engine.find_notes(tags=["python"])
        for note in notes:
            print(f"   - {note.title}")

        # 5. Find by multiple tags
        print("\n5. Find notes with 'important' tag...")
        notes = search_engine.find_notes(tags=["important"])
        for note in notes:
            print(f"   - {note.title} [{', '.join(note.tags)}]")

        # 6. Find by pattern
        print("\n6. Find notes with 'python' in friendly name...")
        notes = search_engine.find_notes(friendly_name_pattern=".*python.*")
        for note in notes:
            print(f"   - {note.title} ({note.friendly_name})")

        # 7. Advanced search with tag boosting
        print("\n7. Advanced search with tag boosting...")
        results = search_engine.advanced_search(
            query="Python",
            boost_tags=["important"],
            fuzzy=False
        )
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")
            if "important" in r.note.tags:
                print(f"         (boosted - has 'important' tag)")

        # 8. Combined search criteria
        print("\n8. Combined search: 'data' + python tag...")
        results = search_engine.advanced_search(
            query="data",
            tags=["python"],
            fuzzy=False
        )
        for r in results:
            print(f"   [{r.score:.2f}] {r.note.title}")

        # 9. Text analysis
        print("\n9. Text analysis example...")
        sample_text = """
        Python is a versatile programming language used for web development,
        data science, machine learning, and automation. Python's simple syntax
        makes it ideal for beginners while remaining powerful for experts.
        """

        print("   Extracting keywords...")
        keywords = text_analyzer.extract_keywords(sample_text, max_keywords=5)
        print(f"   Keywords: {keywords}")

        print("\n   Word frequency...")
        freq = text_analyzer.extract_frequent_words(sample_text, max_words=5)
        for word, count in freq:
            print(f"   - {word}: {count}")

        print("\n   Generating summary...")
        summary = text_analyzer.generate_summary(sample_text, max_sentences=1)
        print(f"   Summary: {summary}")

        # 10. Fuzzy match scoring
        print("\n10. Fuzzy match scoring examples...")
        test_cases = [
            ("Python programming", "Python"),
            ("Python programming", "Pythn"),
            ("Python programming", "Java"),
            ("machine learning", "machin lerning"),
        ]
        for text, query in test_cases:
            score = search_engine.fuzzy_match(text, query)
            print(f"   '{query}' in '{text}': {score:.1f}")

        print("\n=== Example complete ===")


if __name__ == "__main__":
    main()
